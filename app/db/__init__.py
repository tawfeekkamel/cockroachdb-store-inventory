"""Database connection pooling, failover, and transaction resilience utilities."""

from app.db.pool import FailoverConnectionManager
from app.db.resilience import (
    TransactionMetrics,
    derive_payment_idempotency_key,
    is_connection_error,
    is_idempotency_conflict,
    is_serialization_error,
    run_transaction,
)

__all__ = [
    "FailoverConnectionManager",
    "TransactionMetrics",
    "derive_payment_idempotency_key",
    "is_connection_error",
    "is_idempotency_conflict",
    "is_serialization_error",
    "run_transaction",
]
