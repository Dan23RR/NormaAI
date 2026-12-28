"""The metrics in memory name routes, not paths.

A path holds the identifiers of the documents and clients of an organisation, and
``/api/v1/metrics`` is read by the administrators of all of them.
"""

from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api import middleware
from src.api.middleware import RequestMetrics, register_middleware

DOCUMENT = "6f1c7d2e-0b51-4a53-9e0e-3a4f3c1d2b10"


@pytest.fixture
def recorded():
    """An application with two routes and metrics of its own."""
    app = FastAPI()
    register_middleware(app)

    @app.get("/api/v1/documents/{check_id}")
    async def document(check_id: str):
        return {"id": check_id}

    @app.get("/api/v1/broken/{check_id}")
    async def broken(check_id: str):
        raise RuntimeError(check_id)

    metrics = RequestMetrics()
    with patch.object(middleware, "metrics", metrics):
        yield TestClient(app, raise_server_exceptions=False), metrics


def test_a_request_is_counted_under_its_route(recorded):
    client, metrics = recorded
    for path in (f"documents/{DOCUMENT}", "documents/another", f"broken/{DOCUMENT}"):
        client.get(f"/api/v1/{path}")
    counted = metrics.summary()["endpoints"]
    assert DOCUMENT not in str(counted)
    assert counted["GET /api/v1/documents/{check_id}"]["count"] == 2
    assert counted["GET /api/v1/broken/{check_id}"]["count"] == 1


def test_paths_that_do_not_exist_take_one_place(recorded):
    """Until 28 December 2026 each one kept a place of its own in memory."""
    client, metrics = recorded
    for n in range(20):
        assert client.get(f"/nothing/{n}").status_code == 404
    assert list(metrics.summary()["endpoints"]) == ["GET <unmatched>"]
