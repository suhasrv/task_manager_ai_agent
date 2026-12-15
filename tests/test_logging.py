"""Tests for unified backend and frontend diagnostic logging and rolling retention."""
import json
from datetime import datetime, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.utils import app_logger
from backend.utils.app_logger import (
    sanitize_text,
    sanitize_dict,
    record_event,
    read_events,
    clear_events,
    get_retention_policy,
)
from frontend.api.client import APIClient


def test_secret_sanitization():
    raw = "api_key=sk-supersecret123 token=ghp_abc123456"
    cleaned = sanitize_text(raw)
    assert "sk-supersecret123" not in cleaned
    assert "ghp_abc123456" not in cleaned
    assert "***REDACTED***" in cleaned

    d = sanitize_dict({"NVIDIA_API_KEY": "nvapi-secret", "title": "Safe Task"})
    assert d["NVIDIA_API_KEY"] == "***REDACTED***"
    assert d["title"] == "Safe Task"


def test_rolling_cap_deletes_old_logs_after_limit(monkeypatch):
    clear_events()
    monkeypatch.setenv("LOG_MAX_ENTRIES", "30")
    monkeypatch.setenv("LOG_RETENTION_MINUTES", "30")
    assert get_retention_policy() == (30, 30)

    for i in range(40):
        record_event(
            layer="backend",
            level="INFO",
            event="rolling_test",
            message=f"log-item-{i}",
            method="GET",
            endpoint=f"/api/v1/test/{i}",
        )

    data = read_events(limit=100)
    assert data["summary"]["total"] == 30
    assert data["retention"]["max_entries"] == 30
    messages = [e["what"]["message"] for e in data["events"]]
    # Oldest 0..9 deleted, newest 10..39 kept (newest first)
    assert messages[0] == "log-item-39"
    assert messages[-1] == "log-item-10"
    assert "log-item-0" not in messages
    assert "log-item-9" not in messages

    # Verify text log file is also bounded to 30 lines
    backend_lines = [
        ln for ln in app_logger._BACKEND_LOG_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    assert len(backend_lines) <= 30


def test_short_time_expiry_deletes_stale_logs(monkeypatch):
    clear_events()
    monkeypatch.setenv("LOG_MAX_ENTRIES", "30")
    monkeypatch.setenv("LOG_RETENTION_MINUTES", "20")

    old_ts = (datetime.now() - timedelta(minutes=25)).isoformat(timespec="milliseconds")
    fresh_ts = datetime.now().isoformat(timespec="milliseconds")
    stale_entry = {
        "id": "old1",
        "timestamp": old_ts,
        "layer": "backend",
        "level": "INFO",
        "event": "stale_event",
        "request_id": "req-stale",
        "where": {"method": "GET", "endpoint": "/old", "source": "", "location": ""},
        "what": {"message": "expired message", "status_code": 200, "duration_ms": 5.0, "error_type": "", "detail": "", "traceback": ""},
    }
    fresh_entry = {
        "id": "new1",
        "timestamp": fresh_ts,
        "layer": "backend",
        "level": "INFO",
        "event": "fresh_event",
        "request_id": "req-fresh",
        "where": {"method": "GET", "endpoint": "/fresh", "source": "", "location": ""},
        "what": {"message": "active message", "status_code": 200, "duration_ms": 5.0, "error_type": "", "detail": "", "traceback": ""},
    }
    app_logger._ensure_logs_dir()
    app_logger._EVENTS_FILE.write_text(
        json.dumps(stale_entry) + "\n" + json.dumps(fresh_entry) + "\n",
        encoding="utf-8",
    )

    data = read_events(limit=50)
    assert data["summary"]["total"] == 1
    assert data["events"][0]["id"] == "new1"


def test_backend_validation_error_and_request_id_logged():
    client = TestClient(app)
    resp = client.post(
        "/api/v1/tasks",
        json={},  # Missing required 'title' -> triggers 422 RequestValidationError
        headers={"X-Request-ID": "req-test422", "X-UI-Source": "Create Task -> test"},
    )
    assert resp.status_code == 422
    assert resp.headers.get("X-Request-ID") == "req-test422"

    logs_resp = client.get("/api/v1/logs?layer=backend&level=WARNING&search=req-test422")
    assert logs_resp.status_code == 200
    payload = logs_resp.json()
    assert len(payload["events"]) >= 1
    evt = payload["events"][0]
    assert evt["request_id"] == "req-test422"
    assert evt["where"]["method"] == "POST"
    assert evt["where"]["endpoint"] == "/api/v1/tasks"
    assert evt["where"]["source"] == "Create Task -> test"
    assert evt["what"]["status_code"] == 422
    assert evt["what"]["error_type"] == "RequestValidationError"


def test_frontend_api_client_network_error_logged():
    api = APIClient()
    with patch.object(api._client, "request", side_effect=ConnectionError("Connection refused test")):
        result = api.list_tasks()
        assert result == []

    events = read_events(layer="frontend", level="ERROR", search="Connection refused test")["events"]
    assert len(events) >= 1
    latest = events[0]
    assert latest["where"]["method"] == "GET"
    assert latest["where"]["endpoint"] == "/tasks"
    assert latest["what"]["error_type"] == "ConnectionError"
    assert "Connection refused test" in latest["what"]["message"]
