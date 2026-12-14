"""Transaction management: serialization retry (40001), idempotency, and failover."""

from __future__ import annotations

import logging
import random
import threading
import time
import uuid
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Callable, TypeVar

import psycopg
import psycopg_pool

from app.config import settings
from app.db.pool import FailoverConnectionManager

logger = logging.getLogger(__name__)
T = TypeVar("T")

_SERIALIZATION_STATES = {"40001", "40P01"}
_SERIALIZATION_MARKERS = (
    "restart transaction",
    "RETRY_SERIALIZABLE",
    "TransactionRetryWithProtoRefreshError",
    "SerializationFailure",
)


@dataclass
class TransactionMetrics:
    """Thread-safe telemetry counters for transaction execution and fault recovery."""

    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    total_transactions: int = 0
    committed_transactions: int = 0
    failed_transactions: int = 0
    serialization_retries: int = 0
    connection_failover_retries: int = 0
    idempotent_replays: int = 0
    latencies_ms: list[float] = field(default_factory=list)

    def record_serialization_retry(self) -> None:
        with self._lock:
            self.serialization_retries += 1

    def record_failover_retry(self) -> None:
        with self._lock:
            self.connection_failover_retries += 1

    def record_idempotent_replay(self) -> None:
        with self._lock:
            self.idempotent_replays += 1

    def record_attempt_start(self) -> None:
        with self._lock:
            self.total_transactions += 1

    def record_commit(self, latency_ms: float) -> None:
        with self._lock:
            self.committed_transactions += 1
            if len(self.latencies_ms) < 10_000:
                self.latencies_ms.append(latency_ms)

    def record_failure(self) -> None:
        with self._lock:
            self.failed_transactions += 1

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            lats = sorted(self.latencies_ms)
            n = len(lats)
            avg_ms = round(sum(lats) / n, 2) if n else 0.0
            p95_ms = round(lats[min(n - 1, int(0.95 * n))], 2) if n else 0.0
            return {
                "total_transactions": self.total_transactions,
                "committed_transactions": self.committed_transactions,
                "failed_transactions": self.failed_transactions,
                "serialization_retries": self.serialization_retries,
                "connection_failover_retries": self.connection_failover_retries,
                "idempotent_replays": self.idempotent_replays,
                "avg_latency_ms": avg_ms,
                "p95_latency_ms": p95_ms,
            }


def is_serialization_error(exc: BaseException) -> bool:
    """Return True if *exc* represents a CockroachDB / PostgreSQL retryable serialization conflict."""
    if isinstance(exc, (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)):
        return True
    sqlstate = getattr(exc, "sqlstate", None)
    if sqlstate in _SERIALIZATION_STATES:
        return True
    msg = str(exc)
    return any(marker in msg for marker in _SERIALIZATION_MARKERS)


def is_connection_error(exc: BaseException) -> bool:
    """Return True if *exc* indicates a lost, refused, or timed-out database connection."""
    if isinstance(
        exc,
        (
            psycopg.OperationalError,
            psycopg.InterfaceError,
            psycopg.errors.AdminShutdown,
            psycopg.errors.CrashShutdown,
            psycopg.errors.CannotConnectNow,
            psycopg_pool.PoolTimeout,
        ),
    ):
        return True
    sqlstate = getattr(exc, "sqlstate", None) or ""
    return sqlstate.startswith("08") or sqlstate.startswith("57P")


def is_idempotency_conflict(exc: BaseException) -> bool:
    """Return True if *exc* is a UNIQUE violation on an idempotency_key column."""
    if not isinstance(exc, psycopg.errors.UniqueViolation):
        return False
    msg = str(exc).lower()
    return "idempotency_key" in msg


def derive_payment_idempotency_key(order_idempotency_key: uuid.UUID) -> uuid.UUID:
    """Deterministically derive a payment idempotency key from the order key."""
    return uuid.uuid5(uuid.NAMESPACE_OID, f"payment:{order_idempotency_key}")


def _jittered_backoff(attempt: int, base_delay: float, max_delay: float) -> float:
    cap = min(max_delay, base_delay * (2**attempt))
    return random.uniform(0.0, cap)


def run_transaction(
    manager: FailoverConnectionManager,
    op: Callable[[psycopg.Connection], T],
    *,
    metrics: TransactionMetrics | None = None,
    max_retries: int | None = None,
    max_failover_retries: int | None = None,
    base_delay: float | None = None,
    max_delay: float | None = None,
    after_commit_hook: Callable[[], None] | None = None,
) -> T:
    """Execute *op(conn)* inside a SERIALIZABLE CockroachDB transaction with automatic retry & failover.

    Handles two distinct failure classes:
    1. Serialization conflicts (SQLSTATE 40001 / 40P01): rolls back and retries with
       exponential backoff + full jitter.
    2. Connection / node failures (OperationalError, InterfaceError, AdminShutdown, PoolTimeout):
       discards the broken socket, notifies *manager* to purge/switch endpoints, waits
       briefly for HAProxy/Raft failover, and retries on a surviving node.
    """
    max_ser = settings.max_serialization_retries if max_retries is None else max_retries
    max_conn = settings.failover_max_attempts if max_failover_retries is None else max_failover_retries
    b_delay = settings.base_retry_delay if base_delay is None else base_delay
    m_delay = settings.max_retry_delay if max_delay is None else max_delay

    ser_attempt = 0
    conn_attempt = 0
    had_connection_error = False
    started_at = time.perf_counter()

    if metrics is not None:
        metrics.record_attempt_start()

    while True:
        try:
            with manager.connection() as conn:
                try:
                    with conn.transaction():
                        result = op(conn)
                    if after_commit_hook is not None:
                        after_commit_hook()
                    if had_connection_error:
                        manager.record_recovery()
                    if metrics is not None:
                        metrics.record_commit((time.perf_counter() - started_at) * 1000.0)
                    return result
                except BaseException as exc:
                    if is_connection_error(exc):
                        # Ensure a half-broken socket is never put back into the pool.
                        with suppress(Exception):
                            conn.close()
                    raise
        except Exception as exc:
            if is_serialization_error(exc):
                if ser_attempt >= max_ser:
                    if metrics is not None:
                        metrics.record_failure()
                    logger.error("Exhausted %d serialization retries: %s", max_ser, exc)
                    raise
                delay = _jittered_backoff(ser_attempt, b_delay, m_delay)
                ser_attempt += 1
                if metrics is not None:
                    metrics.record_serialization_retry()
                logger.warning(
                    "Serialization conflict (attempt %d/%d), retrying in %.3fs: %s",
                    ser_attempt,
                    max_ser,
                    delay,
                    exc,
                )
                time.sleep(delay)
                continue

            if is_connection_error(exc):
                if conn_attempt >= max_conn:
                    if metrics is not None:
                        metrics.record_failure()
                    logger.error("Exhausted %d connection failover attempts: %s", max_conn, exc)
                    raise
                had_connection_error = True
                manager.handle_connection_error(exc)
                delay = min(
                    settings.failover_max_delay,
                    settings.failover_base_delay * (1.4**conn_attempt),
                )
                delay = random.uniform(delay * 0.5, delay)
                conn_attempt += 1
                if metrics is not None:
                    metrics.record_failover_retry()
                logger.warning(
                    "Connection failover (attempt %d/%d), retrying in %.3fs: %s",
                    conn_attempt,
                    max_conn,
                    delay,
                    exc,
                )
                time.sleep(delay)
                continue

            if metrics is not None:
                metrics.record_failure()
            raise
