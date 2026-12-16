import os
import time
import uuid
from typing import List, Dict, Any, Optional
import httpx
import streamlit as st
from dotenv import load_dotenv

from frontend.utils.client_logger import (
    setup_logging,
    record_event,
    read_events,
    clear_events,
    generate_request_id,
    extract_failure_location,
    format_traceback,
)

try:
    load_dotenv()
except Exception:
    pass


def _current_ui_view() -> str:
    """Safely read active Streamlit view name for endpoint caller attribution."""
    try:
        return str(st.session_state.get("active_page", "AppShell"))
    except Exception:
        return "APIClient"


def _demo_session_id() -> str:
    """Return stable per-browser-session ID for demo chat rate limiting."""
    try:
        if "demo_session_id" not in st.session_state:
            st.session_state["demo_session_id"] = uuid.uuid4().hex
        return str(st.session_state["demo_session_id"])
    except Exception:
        return "cli-session"


def _normalize_api_url(url: str) -> str:
    """Normalize backend base URL and ensure /api/v1 router prefix is present."""
    cleaned = str(url).strip().rstrip("/")
    if cleaned and not cleaned.endswith("/api/v1"):
        cleaned = f"{cleaned}/api/v1"
    return cleaned


def _resolve_base_url() -> str:
    """Resolve backend API URL: Streamlit secrets first, then env vars, then local default."""
    # 1. Streamlit Cloud secrets (supports both API_BASE_URL and API_URL)
    for key in ("API_BASE_URL", "API_URL"):
        try:
            url = st.secrets[key]
            if url:
                return _normalize_api_url(str(url))
        except Exception:
            pass
    # 2. Environment variables
    for key in ("API_BASE_URL", "API_URL"):
        url = os.getenv(key)
        if url:
            return _normalize_api_url(url)
    # 3. Local development default
    return "http://127.0.0.1:8000/api/v1"


_resolve_api_url = _resolve_base_url
BASE_URL = _resolve_base_url()


@st.cache_data(ttl=30, show_spinner=False)
def get_health(base_url: str) -> bool:
    """Cached backend health check (30s TTL) to avoid per-rerun connection floods."""
    return APIClient(base_url)._check_health_uncached()


@st.cache_data(ttl=30, show_spinner=False)
def _cached_list_tasks(
    base_url: str,
    status: Optional[str],
    priority: Optional[str],
    limit: int,
    offset: int,
) -> List[Dict[str, Any]]:
    return APIClient(base_url)._list_tasks_uncached(
        status=status, priority=priority, limit=limit, offset=offset
    )


@st.cache_data(ttl=30, show_spinner=False)
def _cached_prompt_version(base_url: str) -> Dict[str, Any]:
    return APIClient(base_url)._get_prompt_version_uncached()


@st.cache_data(ttl=30, show_spinner=False)
def _cached_eval_summary(base_url: str) -> Dict[str, Any]:
    return APIClient(base_url)._get_eval_summary_uncached()


@st.cache_data(ttl=30, show_spinner=False)
def _cached_chat_quota(base_url: str, session_id: str) -> Dict[str, Any]:
    return APIClient(base_url)._get_chat_quota_uncached()


def _invalidate_api_cache() -> None:
    """Clear Streamlit API data cache after mutations."""
    try:
        st.cache_data.clear()
    except Exception:
        pass


class APIClient:
    """
    Robust HTTP API Client connecting the Streamlit frontend to the FastAPI backend.
    Includes explicit timeouts, zero auto-retry floods, TTL caching, and error telemetry.
    """
    _instance = None

    def __new__(cls, base_url: Optional[str] = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, base_url: Optional[str] = None):
        if getattr(self, "_initialized", False):
            # Always re-resolve URL if none explicitly passed so st.secrets overrides stale defaults
            if base_url:
                self.base_url = _normalize_api_url(base_url)
            else:
                self.base_url = _resolve_base_url()
            return

        setup_logging(layer="frontend", level="INFO")
        self.base_url = _normalize_api_url(base_url) if base_url else _resolve_base_url()

        self._client = httpx.Client(
            timeout=httpx.Timeout(15.0, connect=10.0),
            limits=httpx.Limits(max_keepalive_connections=10, max_connections=20),
            transport=httpx.HTTPTransport(retries=0),
        )
        self._last_health_state: Optional[bool] = None
        self.last_error: Optional[Dict[str, Any]] = None
        self._initialized = True

        record_event(
            layer="frontend",
            level="INFO",
            event="client_init",
            message=f"Frontend APIClient initialized pointing to {self.base_url}",
            source="APIClient.__init__",
            location="frontend/api/client.py",
        )

    def _request(
        self,
        method: str,
        endpoint: str,
        action: str,
        *,
        return_on_error: Any = None,
        raise_on_error: bool = False,
        suppress_404: bool = False,
        silent_success: bool = False,
        **kwargs,
    ) -> Any:
        """
        Unified HTTP request wrapper capturing WHEN, WHERE, and WHAT happened
        across every frontend-to-backend API call.
        """
        req_id = generate_request_id()
        ui_view = _current_ui_view()
        ui_source = f"{ui_view} -> APIClient.{action}"
        url = f"{self.base_url}{endpoint}"

        headers = dict(kwargs.pop("headers", {}) or {})
        headers["X-Request-ID"] = req_id
        headers["X-UI-Source"] = ui_source
        headers["X-Session-ID"] = _demo_session_id()

        t0 = time.time()
        try:
            res = self._client.request(method, url, headers=headers, **kwargs)
            dur_ms = (time.time() - t0) * 1000

            if suppress_404 and res.status_code == 404:
                return None

            if res.status_code >= 400:
                detail_payload: Any = res.text[:500]
                backend_where = ""
                try:
                    parsed = res.json()
                    detail_payload = parsed.get("detail", parsed)
                    backend_where = parsed.get("where", "")
                except Exception:
                    pass

                lvl = "ERROR" if res.status_code >= 500 else "WARNING"
                err_record = record_event(
                    layer="frontend",
                    level=lvl,
                    event="api_http_error",
                    message=f"{method} {endpoint} returned HTTP {res.status_code}: {detail_payload}",
                    request_id=req_id,
                    method=method,
                    endpoint=endpoint,
                    status_code=res.status_code,
                    duration_ms=dur_ms,
                    source=ui_source,
                    location=backend_where or "frontend/api/client.py:_request",
                    error_type=f"HTTP_{res.status_code}",
                    detail=detail_payload,
                )
                self.last_error = err_record
                res.raise_for_status()

            if not silent_success:
                lvl = "WARNING" if dur_ms >= 1500 else "INFO"
                evt = "slow_api_call" if dur_ms >= 1500 else "api_call"
                record_event(
                    layer="frontend",
                    level=lvl,
                    event=evt,
                    message=f"{method} {endpoint} succeeded (HTTP {res.status_code})",
                    request_id=req_id,
                    method=method,
                    endpoint=endpoint,
                    status_code=res.status_code,
                    duration_ms=dur_ms,
                    source=ui_source,
                    location="frontend/api/client.py:_request",
                )

            if res.status_code == 204 or not res.text:
                return True if method.upper() == "DELETE" else return_on_error
            return res.json()

        except httpx.HTTPStatusError:
            if raise_on_error:
                raise
            return return_on_error
        except Exception as exc:
            dur_ms = (time.time() - t0) * 1000
            loc = extract_failure_location(exc)
            err_record = record_event(
                layer="frontend",
                level="ERROR",
                event="api_network_error",
                message=f"{method} {endpoint} failed ({type(exc).__name__}): {exc}",
                request_id=req_id,
                method=method,
                endpoint=endpoint,
                duration_ms=dur_ms,
                source=ui_source,
                location=loc,
                error_type=type(exc).__name__,
                detail=str(exc),
                tb=format_traceback(exc),
            )
            self.last_error = err_record
            if raise_on_error:
                raise
            return return_on_error

    def check_health(self, bypass_cache: bool = False) -> bool:
        """Check if backend is healthy (30s cached by default)."""
        if bypass_cache:
            return self._check_health_uncached()
        return get_health(self.base_url)

    def _check_health_uncached(self) -> bool:
        """Direct uncached health check with strict 10s timeout."""
        t0 = time.time()
        try:
            res = self._client.get(f"{self.base_url}/health", timeout=10.0)
            healthy = res.status_code == 200
            if self._last_health_state is False and healthy:
                record_event(
                    layer="frontend",
                    level="INFO",
                    event="backend_recovered",
                    message="Backend connectivity restored on /health",
                    method="GET",
                    endpoint="/health",
                    status_code=res.status_code,
                    duration_ms=(time.time() - t0) * 1000,
                    source=f"{_current_ui_view()} -> APIClient.check_health",
                )
            elif not healthy and self._last_health_state is not False:
                record_event(
                    layer="frontend",
                    level="ERROR",
                    event="backend_unhealthy",
                    message=f"Backend health check returned HTTP {res.status_code}",
                    method="GET",
                    endpoint="/health",
                    status_code=res.status_code,
                    duration_ms=(time.time() - t0) * 1000,
                    source=f"{_current_ui_view()} -> APIClient.check_health",
                )
            self._last_health_state = healthy
            return healthy
        except Exception as exc:
            if self._last_health_state is not False:
                record_event(
                    layer="frontend",
                    level="ERROR",
                    event="backend_unreachable",
                    message=f"Backend unreachable at {self.base_url}/health ({type(exc).__name__})",
                    method="GET",
                    endpoint="/health",
                    duration_ms=(time.time() - t0) * 1000,
                    source=f"{_current_ui_view()} -> APIClient.check_health",
                    location=extract_failure_location(exc),
                    error_type=type(exc).__name__,
                    detail=str(exc),
                )
            self._last_health_state = False
            return False

    def list_tasks(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        bypass_cache: bool = False,
    ) -> List[Dict[str, Any]]:
        """List tasks with optional filtering (30s cached)."""
        if bypass_cache:
            return self._list_tasks_uncached(status=status, priority=priority, limit=limit, offset=offset)
        return _cached_list_tasks(self.base_url, status, priority, limit, offset)

    def _list_tasks_uncached(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Direct uncached task fetch with explicit 15s timeout."""
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        if status and status.lower() != "all":
            params["status"] = status.lower()
        if priority and priority.lower() != "all":
            params["priority"] = priority.lower()

        data = self._request(
            "GET",
            "/tasks",
            "list_tasks",
            params=params,
            timeout=15.0,
            return_on_error=[],
            silent_success=True,
        )
        return data if isinstance(data, list) else []

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get a single task by ID."""
        return self._request(
            "GET",
            f"/tasks/{task_id}",
            "get_task",
            timeout=10.0,
            return_on_error=None,
            suppress_404=True,
        )

    def create_task(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new task."""
        res = self._request(
            "POST",
            "/tasks",
            "create_task",
            json=task_data,
            timeout=15.0,
            raise_on_error=True,
            return_on_error={},
        )
        _invalidate_api_cache()
        return res

    def update_task(self, task_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update task fields."""
        res = self._request(
            "PATCH",
            f"/tasks/{task_id}",
            "update_task",
            json=updates,
            timeout=15.0,
            return_on_error=None,
        )
        _invalidate_api_cache()
        return res

    def delete_task(self, task_id: str) -> bool:
        """Delete a task by ID."""
        res = self._request(
            "DELETE",
            f"/tasks/{task_id}",
            "delete_task",
            timeout=15.0,
            return_on_error=False,
        )
        _invalidate_api_cache()
        return bool(res)

    def delete_tasks(self, task_ids: List[str]) -> int:
        """Batch delete multiple tasks by ID. Returns count of successfully deleted tasks."""
        deleted_count = 0
        for tid in task_ids:
            if self._request(
                "DELETE",
                f"/tasks/{tid}",
                "delete_task",
                timeout=15.0,
                return_on_error=False,
            ):
                deleted_count += 1
        _invalidate_api_cache()
        return deleted_count

    def agent_chat(
        self,
        message: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Chat with the LangGraph AI Task Manager Agent."""
        payload: Dict[str, Any] = {"message": message}
        if history:
            payload["history"] = history
        resp = self._request(
            "POST",
            "/agent/chat",
            "agent_chat",
            json=payload,
            timeout=180.0,
            return_on_error=None,
        )
        if resp is None:
            last = self.last_error or {}
            err_msg = (
                last.get("message")
                or last.get("what", {}).get("message")
                or "Could not reach AI Agent"
            )
            is_rate_limit = last.get("status_code") == 429 or (last.get("what") or {}).get("status_code") == 429
            return {
                "status": "rate_limited" if is_rate_limit else "error",
                "error": err_msg,
                "output": err_msg if is_rate_limit else f"Could not reach AI Agent: {err_msg}",
            }
        _invalidate_api_cache()
        return resp

    def search_tasks(self, query: str) -> Dict[str, Any]:
        """Semantic search for tasks using vector embeddings."""
        resp = self._request(
            "GET",
            "/search",
            "search_tasks",
            params={"q": query},
            timeout=20.0,
            return_on_error={"results": {"ids": [[]]}, "tasks": []},
        )
        return resp if isinstance(resp, dict) else {"results": {"ids": [[]]}, "tasks": []}

    def get_summary(self) -> Dict[str, Any]:
        """Get AI-generated task workload summary."""
        return self._request(
            "GET",
            "/agent/summary",
            "get_summary",
            timeout=120.0,
            return_on_error={"status": "error", "output": "Failed to fetch summary"},
        )

    def get_next_task(self) -> Dict[str, Any]:
        """Get AI recommendation for next priority item."""
        return self._request(
            "GET",
            "/agent/next-task",
            "get_next_task",
            timeout=120.0,
            return_on_error={"status": "error", "output": "Failed to fetch next task"},
        )

    def get_prompt_version(self, bypass_cache: bool = False) -> Dict[str, Any]:
        """Get active prompt version and orchestration metadata (30s cached)."""
        if bypass_cache:
            return self._get_prompt_version_uncached()
        return _cached_prompt_version(self.base_url)

    def _get_prompt_version_uncached(self) -> Dict[str, Any]:
        return self._request(
            "GET",
            "/agent/prompt-version",
            "get_prompt_version",
            timeout=10.0,
            silent_success=True,
            return_on_error={"active_version": "v2.0.0", "orchestration": "LangGraph StateGraph"},
        )

    def get_eval_summary(self, bypass_cache: bool = False) -> Dict[str, Any]:
        """Get benchmark evaluation scores history (30s cached)."""
        if bypass_cache:
            return self._get_eval_summary_uncached()
        return _cached_eval_summary(self.base_url)

    def _get_eval_summary_uncached(self) -> Dict[str, Any]:
        return self._request(
            "GET",
            "/agent/eval-summary",
            "get_eval_summary",
            timeout=10.0,
            silent_success=True,
            return_on_error={"eval_history": []},
        )

    def get_chat_quota(self, bypass_cache: bool = False) -> Dict[str, Any]:
        """Get remaining hourly AI chat quota for this session (30s cached)."""
        if bypass_cache:
            return self._get_chat_quota_uncached()
        return _cached_chat_quota(self.base_url, _demo_session_id())

    def _get_chat_quota_uncached(self) -> Dict[str, Any]:
        return self._request(
            "GET",
            "/agent/quota",
            "get_chat_quota",
            timeout=10.0,
            silent_success=True,
            return_on_error={"limit": 20, "used": 0, "remaining": 20},
        )

    def reset_demo_data(self) -> Dict[str, Any]:
        """Reset demo workspace tasks and vector index to starter state."""
        res = self._request(
            "POST",
            "/demo/reset",
            "reset_demo_data",
            timeout=30.0,
            return_on_error={"status": "error"},
        )
        _invalidate_api_cache()
        return res

    def get_logs(
        self,
        layer: Optional[str] = None,
        level: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        Fetch structured logs from backend /logs API, falling back seamlessly
        to local logs/events.jsonl when the backend service is offline.
        """
        params: Dict[str, Any] = {"limit": limit}
        if layer and layer.lower() != "all":
            params["layer"] = layer.lower()
        if level and level.lower() != "all":
            params["level"] = level.upper()
        if search and search.strip():
            params["search"] = search.strip()

        try:
            res = self._client.get(f"{self.base_url}/logs", params=params, timeout=4.0)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return read_events(layer=layer, level=level, search=search, limit=limit)

    def clear_logs(self) -> bool:
        """Clear logs cleanly via backend endpoint or local event store."""
        try:
            res = self._client.delete(f"{self.base_url}/logs", timeout=4.0)
            if res.status_code == 200:
                return True
        except Exception:
            pass
        return clear_events()
