"""Shared pytest fixtures for database connectivity and FastAPI client."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api import app
from app.db.pool import FailoverConnectionManager
from app.db.resilience import TransactionMetrics
from app.repository import StoreRepository


@pytest.fixture(scope="session")
def db_manager():
    mgr = FailoverConnectionManager()
    mgr.open()
    try:
        yield mgr
    finally:
        mgr.close()


@pytest.fixture()
def repo(db_manager):
    metrics = TransactionMetrics()
    return StoreRepository(db_manager, metrics)


@pytest.fixture(scope="session")
def api_client():
    with TestClient(app) as client:
        yield client
