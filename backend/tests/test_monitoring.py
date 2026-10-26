from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

pytest.importorskip("prometheus_client")

from server import main as main_module  # noqa: E402
from server.monitoring import PrometheusMiddleware, metrics_response  # noqa: E402


def test_prometheus_metrics_use_route_templates_not_raw_paths() -> None:
    app = FastAPI()
    app.add_middleware(PrometheusMiddleware)

    @app.get("/items/{item_id}")
    def item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    @app.get("/metrics")
    def metrics():
        return metrics_response()

    with TestClient(app) as client:
        response = client.get("/items/42")
        assert response.status_code == 200

        payload = client.get("/metrics")
        assert payload.status_code == 200
        assert "text/plain" in payload.headers["content-type"]
        assert "connected_it_http_requests_total" in payload.text
        assert 'route="/items/{item_id}"' in payload.text
        assert 'status="200"' in payload.text
        assert "/items/42" not in payload.text
        assert "connected_it_http_request_duration_seconds_count" in payload.text
        assert "connected_it_http_requests_in_progress" in payload.text


def test_health_reports_database_ready() -> None:
    result = main_module.health()
    assert isinstance(result, dict)
    assert result == {
        "status": "ok",
        "database": "ok",
        "version": "0.7.1",
    }


def test_health_returns_503_when_database_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_session():
        raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(main_module, "SessionLocal", broken_session)
    result = main_module.health()

    assert result.status_code == 503
    assert json.loads(result.body) == {
        "status": "degraded",
        "database": "unavailable",
        "version": "0.7.1",
    }
