"""Tests for health check, invalid inputs, and Gemini error/configuration handling."""

from fastapi.testclient import TestClient

from app.config import get_settings
from app.services.gemini_service import GeminiConfigurationError, GeminiServiceError, gemini_service


def test_health_endpoint(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["service"] == "TraceLab"
    assert "gemini_api_key" not in data


def test_missing_gemini_api_key_returns_configuration_error(client: TestClient, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "YOUR_GEMINI_API_KEY")
    get_settings.cache_clear()
    gemini_service._client = None

    res = client.post(
        "/api/ai/analyze",
        json={"notes": "Measured 4.2 ohms across a metal wire at room temperature."},
    )
    assert res.status_code == 503
    body = res.json()
    assert body["error"] == "GEMINI_NOT_CONFIGURED"
    assert "GEMINI_API_KEY" in body["detail"]


def test_gemini_upstream_failure_propagates_cleanly(client: TestClient, monkeypatch):
    def failing_json(*_args, **_kwargs):
        raise GeminiServiceError("Quota exceeded for test", status_code=429, code="RESOURCE_EXHAUSTED")

    monkeypatch.setattr(gemini_service, "generate_json", failing_json)
    res = client.post(
        "/api/ai/analyze",
        json={"notes": "Measured 4.2 ohms across a metal wire at room temperature."},
    )
    assert res.status_code == 429
    assert res.json()["error"] == "RESOURCE_EXHAUSTED"


def test_invalid_input_validation(client: TestClient):
    res = client.post("/api/experiments", json={"title": ""})
    assert res.status_code == 422

    res_missing = client.get("/api/experiments/99999")
    assert res_missing.status_code == 404
