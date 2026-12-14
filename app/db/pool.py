"""Connection pool manager with health checks and automatic failover."""

from __future__ import annotations

import logging
import threading
from contextlib import contextmanager, suppress
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import Settings, settings

logger = logging.getLogger(__name__)


class FailoverConnectionManager:
    """Manages a psycopg_pool.ConnectionPool with health probing and endpoint failover.

    In the default cluster topology, all SQL connections go through HAProxy
    (``localhost:26257``), which routes round-robin across healthy CockroachDB
    nodes via ``/health?ready=1``. If multiple direct node DSNs are supplied in
    ``CRDB_URLS``, the manager also supports rotating across endpoints on
    connection failure.
    """

    def __init__(self, cfg: Settings = settings) -> None:
        self.cfg = cfg
        self.urls = list(cfg.crdb_urls)
        if not self.urls:
            raise ValueError("At least one CockroachDB connection URL is required")

        self._lock = threading.Lock()
        self._active_index = 0
        self._pool: ConnectionPool | None = None
        self._opened = False

        # Failover telemetry
        self._failover_events = 0
        self._connections_recovered = 0
        self._endpoint_switches = 0
        self._last_error: str | None = None

    @property
    def active_dsn(self) -> str:
        with self._lock:
            return self.urls[self._active_index]

    @property
    def pool(self) -> ConnectionPool:
        if self._pool is None:
            self.open()
        assert self._pool is not None
        return self._pool

    def _build_pool(self, dsn: str) -> ConnectionPool:
        return ConnectionPool(
            conninfo=dsn,
            min_size=self.cfg.pool_min_size,
            max_size=self.cfg.pool_max_size,
            open=False,
            check=ConnectionPool.check_connection,
            timeout=self.cfg.pool_timeout,
            max_lifetime=300.0,
            reconnect_timeout=15.0,
            kwargs={
                "row_factory": dict_row,
                "connect_timeout": self.cfg.connect_timeout,
            },
        )

    def open(self) -> None:
        """Open the connection pool (idempotent)."""
        with self._lock:
            if self._opened and self._pool is not None:
                return
            self._pool = self._build_pool(self.urls[self._active_index])
            self._pool.open(wait=True, timeout=20.0)
            self._opened = True
            logger.info("Opened CockroachDB connection pool on %s", self.urls[self._active_index])

    def close(self) -> None:
        """Close the connection pool cleanly."""
        with self._lock:
            if self._pool is not None:
                with suppress(Exception):
                    self._pool.close()
                self._pool = None
            self._opened = False

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        """Borrow a verified connection from the pool."""
        pool = self.pool
        with pool.connection() as conn:
            yield conn

    def handle_connection_error(self, exc: BaseException) -> None:
        """React to a lost connection by purging stale sockets or rotating endpoints."""
        with self._lock:
            self._failover_events += 1
            self._last_error = str(exc)

            if len(self.urls) > 1:
                old_pool = self._pool
                self._active_index = (self._active_index + 1) % len(self.urls)
                self._endpoint_switches += 1
                new_dsn = self.urls[self._active_index]
                logger.warning("Switching CockroachDB endpoint to %s after error: %s", new_dsn, exc)
                self._pool = self._build_pool(new_dsn)
                self._pool.open(wait=False)
                if old_pool is not None:
                    with suppress(Exception):
                        old_pool.close()
                return

            pool = self._pool

        # Single endpoint (HAProxy): purge dead connections so fresh ones route to live nodes.
        if pool is not None:
            with suppress(Exception):
                pool.check()

    def record_recovery(self) -> None:
        with self._lock:
            self._connections_recovered += 1

    def get_node_id(self) -> int:
        """Return the CockroachDB node_id serving a fresh query."""
        with self.connection() as conn:
            row = conn.execute("SELECT crdb_internal.node_id() AS node_id").fetchone()
            assert row is not None
            return int(row["node_id"])

    def get_stats(self) -> dict[str, object]:
        """Return current pool and failover telemetry."""
        with self._lock:
            pool_stats = self._pool.get_stats() if self._pool is not None else {}
            return {
                "active_dsn": self.urls[self._active_index],
                "configured_endpoints": len(self.urls),
                "failover_events": self._failover_events,
                "connections_recovered": self._connections_recovered,
                "endpoint_switches": self._endpoint_switches,
                "last_error": self._last_error,
                "pool": pool_stats,
            }
