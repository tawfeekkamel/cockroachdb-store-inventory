"""Application configuration loaded from environment variables with sensible defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _parse_urls(raw: str) -> list[str]:
    return [u.strip() for u in raw.split(",") if u.strip()]


@dataclass(frozen=True)
class Settings:
    """Runtime settings for CockroachDB connectivity, pooling, and retry policy."""

    crdb_urls: list[str] = field(
        default_factory=lambda: _parse_urls(
            os.getenv(
                "CRDB_URLS",
                "postgresql://root@localhost:26257/store?sslmode=disable",
            )
        )
    )
    pool_min_size: int = int(os.getenv("POOL_MIN_SIZE", "4"))
    pool_max_size: int = int(os.getenv("POOL_MAX_SIZE", "40"))
    pool_timeout: float = float(os.getenv("POOL_TIMEOUT", "10.0"))
    connect_timeout: int = int(os.getenv("CONNECT_TIMEOUT", "5"))

    # Person 4: Retry on Failed Serialization (SQLSTATE 40001)
    max_serialization_retries: int = int(os.getenv("MAX_RETRIES", "8"))
    base_retry_delay: float = float(os.getenv("BASE_RETRY_DELAY", "0.05"))
    max_retry_delay: float = float(os.getenv("MAX_RETRY_DELAY", "2.0"))

    # Person 4: Connection Failover
    failover_max_attempts: int = int(os.getenv("FAILOVER_MAX_ATTEMPTS", "12"))
    failover_base_delay: float = float(os.getenv("FAILOVER_BASE_DELAY", "0.25"))
    failover_max_delay: float = float(os.getenv("FAILOVER_MAX_DELAY", "1.5"))


settings = Settings()
