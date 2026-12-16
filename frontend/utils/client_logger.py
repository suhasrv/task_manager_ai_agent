"""Pure-stdlib frontend event logger with rolling retention (no backend imports)."""

import json
import logging
import os
import re
import sys
import threading
import traceback
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_LOGS_DIR = _PROJECT_ROOT / "logs"
_EVENTS_FILE = _LOGS_DIR / "events.jsonl"

_DEFAULT_MAX_ENTRIES = 30
_DEFAULT_RETENTION_MINUTES = 30
_WRITE_LOCK = threading.Lock()
_LOGGER = logging.getLogger("task_agent_frontend")

_SENSITIVE_PATTERN = re.compile(
    r"(api[_-]?key|token|password|secret|authorization)\s*[:=]\s*['\"]?[^\s,'\"&}]+",
    re.IGNORECASE,
)


def _get_retention_policy() -> Tuple[int, int]:
    try:
        max_entries = max(1, int(os.getenv("LOG_MAX_ENTRIES", str(_DEFAULT_MAX_ENTRIES))))
    except ValueError:
        max_entries = _DEFAULT_MAX_ENTRIES
    try:
        retention_min = max(1, int(os.getenv("LOG_RETENTION_MINUTES", str(_DEFAULT_RETENTION_MINUTES))))
    except ValueError:
        retention_min = _DEFAULT_RETENTION_MINUTES
    return max_entries, retention_min


def _sanitize_text(value: Any, max_len: int = 1500) -> str:
    if value is None:
        return ""
    text = _SENSITIVE_PATTERN.sub(r"\1=***REDACTED***", str(value))
    return (text[:max_len] + "... [truncated]") if len(text) > max_len else text


def _sanitize_dict(data: Any) -> Any:
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            if any(tok in str(k).lower() for tok in ("key", "token", "secret", "password", "authorization")):
                cleaned[k] = "***REDACTED***"
            else:
                cleaned[k] = _sanitize_dict(v)
        return cleaned
    if isinstance(data, list):
        return [_sanitize_dict(item) for item in data[:25]]
    if isinstance(data, str):
        return _sanitize_text(data, max_len=500)
    return data


def _is_within_retention(ts_str: str, cutoff: datetime) -> bool:
    if not ts_str:
        return True
    try:
        return datetime.fromisoformat(ts_str.replace(" ", "T")) >= cutoff
    except Exception:
        return True


def _prune_events(entries: List[Dict[str, Any]], max_entries: int, retention_minutes: int) -> List[Dict[str, Any]]:
    cutoff = datetime.now() - timedelta(minutes=retention_minutes)
    fresh = [e for e in entries if _is_within_retention(e.get("timestamp", ""), cutoff)]
    return fresh[-max_entries:]


def generate_request_id() -> str:
    """Create a short correlation ID shared with backend requests."""
    return f"req-{uuid.uuid4().hex[:10]}"


def extract_failure_location(exc: Optional[BaseException] = None) -> str:
    """Identify project source file:func:line for an exception."""
    try:
        tb = exc.__traceback__ if exc else sys.exc_info()[2]
        if not tb:
            return "unknown"
        frames = traceback.extract_tb(tb)
        if not frames:
            return "unknown"
        root_str = str(_PROJECT_ROOT).lower()
        app_frames = [f for f in frames if root_str in f.filename.lower() and "venv" not in f.filename.lower()]
        target = app_frames[-1] if app_frames else frames[-1]
        return f"{os.path.relpath(target.filename, _PROJECT_ROOT)}:{target.name}:{target.lineno}"
    except Exception:
        return "unknown"


def format_traceback(exc: Optional[BaseException] = None, max_len: int = 3000) -> str:
    """Extract sanitized traceback string."""
    try:
        raw = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) if exc else traceback.format_exc()
        if raw.strip() in ("", "NoneType: None"):
            return ""
        return _sanitize_text(raw.strip(), max_len=max_len)
    except Exception:
        return ""


def setup_logging(layer: str = "frontend", level: str = "INFO") -> None:
    """Configure stdlib console logging cleanly without backend dependencies."""
    _LOGGER.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not _LOGGER.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s"))
        _LOGGER.addHandler(handler)


def record_event(
    *,
    layer: str = "frontend",
    level: str,
    event: str,
    message: str,
    request_id: Optional[str] = None,
    method: Optional[str] = None,
    endpoint: Optional[str] = None,
    status_code: Optional[int] = None,
    duration_ms: Optional[float] = None,
    source: Optional[str] = None,
    location: Optional[str] = None,
    error_type: Optional[str] = None,
    detail: Any = None,
    tb: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist structured diagnostic event locally with rolling retention."""
    max_entries, retention_minutes = _get_retention_policy()
    lvl = level.upper()
    entry: Dict[str, Any] = {
        "id": uuid.uuid4().hex[:12],
        "timestamp": datetime.now().isoformat(timespec="milliseconds"),
        "layer": layer,
        "level": lvl,
        "event": event,
        "request_id": request_id or "-",
        "where": {
            "method": method or "",
            "endpoint": endpoint or "",
            "source": _sanitize_text(source or "", max_len=200),
            "location": _sanitize_text(location or "", max_len=250),
        },
        "what": {
            "message": _sanitize_text(message, max_len=800),
            "status_code": status_code,
            "duration_ms": round(float(duration_ms), 2) if duration_ms is not None else None,
            "error_type": error_type or "",
            "detail": _sanitize_dict(detail) if isinstance(detail, (dict, list)) else _sanitize_text(detail, max_len=1200),
            "traceback": _sanitize_text(tb or "", max_len=3000),
        },
    }

    with _WRITE_LOCK:
        try:
            _LOGS_DIR.mkdir(parents=True, exist_ok=True)
            existing: List[Dict[str, Any]] = []
            if _EVENTS_FILE.exists():
                for ln in _EVENTS_FILE.read_text(encoding="utf-8").splitlines():
                    if ln.strip():
                        try:
                            existing.append(json.loads(ln))
                        except Exception:
                            continue
            existing.append(entry)
            kept = _prune_events(existing, max_entries=max_entries, retention_minutes=retention_minutes)
            _EVENTS_FILE.write_text(
                "\n".join(json.dumps(item, ensure_ascii=True) for item in kept) + "\n",
                encoding="utf-8",
            )
        except Exception:
            pass

    log_fn = _LOGGER.error if lvl in ("ERROR", "CRITICAL") else (_LOGGER.warning if lvl == "WARNING" else _LOGGER.info)
    log_fn("[%s] %s %s | %s", layer.upper(), method or "", endpoint or event, entry["what"]["message"])
    return entry


def read_events(
    layer: Optional[str] = None,
    level: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> Dict[str, Any]:
    """Read local JSONL events cleanly when backend API is unreachable."""
    max_entries, retention_minutes = _get_retention_policy()
    if not _EVENTS_FILE.exists():
        return {
            "events": [],
            "summary": {"total": 0, "errors": 0, "warnings": 0, "info": 0, "avg_latency_ms": 0.0},
            "retention": {"max_entries": max_entries, "retention_minutes": retention_minutes},
        }

    with _WRITE_LOCK:
        parsed: List[Dict[str, Any]] = []
        try:
            for ln in _EVENTS_FILE.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    try:
                        parsed.append(json.loads(ln))
                    except Exception:
                        continue
            kept = _prune_events(parsed, max_entries=max_entries, retention_minutes=retention_minutes)
            if len(kept) != len(parsed):
                _EVENTS_FILE.write_text(
                    ("\n".join(json.dumps(item, ensure_ascii=True) for item in kept) + "\n") if kept else "",
                    encoding="utf-8",
                )
            parsed = kept
        except Exception:
            parsed = []

    latencies = [
        e["what"]["duration_ms"]
        for e in parsed
        if isinstance(e.get("what", {}).get("duration_ms"), (int, float))
    ]
    filtered = list(reversed(parsed))
    if layer and layer.lower() != "all":
        filtered = [e for e in filtered if (e.get("layer") or "").lower() == layer.lower()]
    if level and level.lower() != "all":
        filtered = [e for e in filtered if (e.get("level") or "").lower() == level.lower()]
    if search and search.strip():
        needle = search.strip().lower()
        filtered = [e for e in filtered if needle in json.dumps(e).lower()]

    return {
        "events": filtered[: max(1, limit)],
        "summary": {
            "total": len(parsed),
            "errors": sum(1 for e in parsed if e.get("level") in ("ERROR", "CRITICAL")),
            "warnings": sum(1 for e in parsed if e.get("level") == "WARNING"),
            "info": sum(1 for e in parsed if e.get("level") == "INFO"),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
        },
        "retention": {"max_entries": max_entries, "retention_minutes": retention_minutes},
    }


def clear_events() -> int:
    """Remove persisted local event log file."""
    with _WRITE_LOCK:
        if not _EVENTS_FILE.exists():
            return 0
        try:
            cnt = len([ln for ln in _EVENTS_FILE.read_text(encoding="utf-8").splitlines() if ln.strip()])
            _EVENTS_FILE.unlink()
            return cnt
        except Exception:
            return 0
