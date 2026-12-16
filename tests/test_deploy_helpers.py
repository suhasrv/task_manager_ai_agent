"""Unit tests for deployment readiness: CORS config, /health, Chroma reseed, rate limiter, and demo reset."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.client import DatabaseManager
from backend.main import app
from backend.services.demo_protection import SlidingWindowRateLimiter
from frontend.api import client as frontend_client


def test_resolve_api_url_env_vs_st_secrets(monkeypatch):
    """_resolve_base_url checks st.secrets (API_BASE_URL/API_URL) first, then env vars, then local default."""
    monkeypatch.setenv("API_BASE_URL", "http://env-should-yield:9000/api/v1")
    monkeypatch.setenv("API_URL", "http://env-url-should-yield:9000/api/v1")
    monkeypatch.setattr(frontend_client.st, "secrets", {"API_BASE_URL": "https://user-space.hf.space"})
    assert frontend_client._resolve_base_url() == "https://user-space.hf.space/api/v1"
    # Re-instantiating singleton APIClient picks up updated st.secrets cleanly
    assert frontend_client.APIClient().base_url == "https://user-space.hf.space/api/v1"

    monkeypatch.setattr(frontend_client.st, "secrets", {"API_URL": "https://render-app.onrender.com/api/v1/"})
    assert frontend_client._resolve_base_url() == "https://render-app.onrender.com/api/v1"

    monkeypatch.setattr(frontend_client.st, "secrets", {})
    assert frontend_client._resolve_base_url() == "http://env-should-yield:9000/api/v1"

    monkeypatch.delenv("API_BASE_URL", raising=False)
    assert frontend_client._resolve_base_url() == "http://env-url-should-yield:9000/api/v1"

    monkeypatch.delenv("API_URL", raising=False)
    assert frontend_client._resolve_base_url() == "http://127.0.0.1:8000/api/v1"
    # Restore singleton clean state for subsequent tests
    frontend_client.APIClient()


def test_frontend_has_no_backend_imports():
    """Frontend package must remain decoupled from backend.* modules (HTTP-only boundary)."""
    import ast
    import pathlib

    for py_file in pathlib.Path("frontend").rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("backend"), (
                        f"{py_file} imports {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("backend"), (
                    f"{py_file} imports from {node.module}"
                )


def test_cors_origins_env_parsing():
    """Settings parses comma-separated CORS_ORIGINS and appends FRONTEND_URL."""
    s1 = Settings(CORS_ORIGINS="https://demo.streamlit.app, http://localhost:8501", FRONTEND_URL="https://extra.hf.space/")
    assert s1.get_cors_origins() == ["https://demo.streamlit.app", "http://localhost:8501", "https://extra.hf.space"]

    s2 = Settings(CORS_ORIGINS="*", FRONTEND_URL="https://my-ui.streamlit.app/")
    assert "https://my-ui.streamlit.app" in s2.get_cors_origins()


def test_root_health_and_sliding_window_rate_limiter():
    """Root /health responds 200 and SlidingWindowRateLimiter caps 20 chats/hr per session."""
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

    limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=3600)
    for i in range(20):
        allowed, rem, _ = limiter.check_and_consume("session-A", now=1000.0 + i)
        assert allowed is True
        assert rem == 19 - i

    # 21st request in session-A within window is blocked
    allowed_21, rem_21, retry = limiter.check_and_consume("session-A", now=1025.0)
    assert allowed_21 is False
    assert rem_21 == 0
    assert retry > 0

    # Different session-B still gets fresh 20-request quota
    allowed_b, rem_b, _ = limiter.check_and_consume("session-B", now=1025.0)
    assert allowed_b is True
    assert rem_b == 19

    # After 1 hour window passes, session-A recovers cleanly
    allowed_later, _, _ = limiter.check_and_consume("session-A", now=5000.0)
    assert allowed_later is True


def test_agent_quota_and_rate_limit_http_429(monkeypatch):
    """POST /api/v1/agent/chat returns HTTP 429 once session quota is exhausted."""
    from backend.api import routes

    test_limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=3600)
    monkeypatch.setattr(routes, "_chat_rate_limiter", test_limiter)

    fake_agent = MagicMock()
    fake_agent.process_user_input = AsyncMock(
        return_value={"status": "success", "output": "ok", "tools_used": [], "provider": "nvidia"}
    )
    monkeypatch.setattr(routes, "get_agent", lambda: fake_agent)

    client = TestClient(app)
    headers = {"X-Session-ID": "quota-test-session"}

    assert client.post("/api/v1/agent/chat", json={"message": "hi 1"}, headers=headers).status_code == 200
    assert client.post("/api/v1/agent/chat", json={"message": "hi 2"}, headers=headers).status_code == 200

    blocked = client.post("/api/v1/agent/chat", json={"message": "hi 3"}, headers=headers)
    assert blocked.status_code == 429
    assert "20" in blocked.json()["detail"] or "limit" in blocked.json()["detail"].lower()

    quota = client.get("/api/v1/agent/quota", headers=headers)
    assert quota.status_code == 200
    assert quota.json()["remaining"] == 0


@pytest.mark.asyncio
async def test_reseed_chroma_if_empty_populates_from_supabase():
    """Empty ChromaDB on ephemeral containers automatically reseeds from Supabase tasks."""
    db = DatabaseManager.__new__(DatabaseManager)
    db.supabase = MagicMock()
    db.supabase.list_tasks = AsyncMock(
        return_value=[
            {"id": "11111111-1111-1111-1111-111111111111", "title": "Deploy HF Space", "description": "Docker SDK", "tags": ["ops"], "priority": "high"},
            {"id": "22222222-2222-2222-2222-222222222222", "title": "Configure secrets", "description": None, "tags": [], "priority": "medium"},
        ]
    )
    db.chroma = MagicMock()
    db.chroma.collection.count.return_value = 0

    count = await db.reseed_chroma_if_empty()
    assert count == 2
    assert db.chroma.add_task_embedding.call_count == 2

    # Already-populated ChromaDB skips redundant reseeding
    db.chroma.add_task_embedding.reset_mock()
    db.chroma.collection.count.return_value = 2
    assert await db.reseed_chroma_if_empty() == 0
    db.chroma.add_task_embedding.assert_not_called()
