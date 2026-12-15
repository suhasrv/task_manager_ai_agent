import json
import os
import re
import sys
import threading
import traceback
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from loguru import logger

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_LOGS_DIR = _PROJECT_ROOT / "logs"
_EVENTS_FILE = _LOGS_DIR / "events.jsonl"
_BACKEND_LOG_FILE = _LOGS_DIR / "backend.log"
_FRONTEND_LOG_FILE = _LOGS_DIR / "frontend.log"

_DEFAULT_MAX_ENTRIES = 30
_DEFAULT_RETENTION_MINUTES = 30

_WRITE_LOCK = threading.Lock()
_CONFIGURED_LAYERS = set()

_SENSITIVE_PATTERN = re.compile(
    r"(api[_-]?key|token|password|secret|authorization)\s*[:=]\s*['\"]?[^\s,'\"&}]+",
    re.IGNORECASE,
)
_LOG_RECORD_START = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:\.\d+)?\s*\|")


def get_retention_policy() -> Tuple[int, int]:
    """Return active (max_entries, retention_minutes) limits from env or defaults."""
    try:
        max_entries = max(1, int(os.getenv("LOG_MAX_ENTRIES", str(_DEFAULT_MAX_ENTRIES))))
    except ValueError:
        max_entries = _DEFAULT_MAX_ENTRIES
    try:
        retention_min = max(1, int(os.getenv("LOG_RETENTION_MINUTES", str(_DEFAULT_RETENTION_MINUTES))))
    except ValueError:
        retention_min = _DEFAULT_RETENTION_MINUTES
    return max_entries, retention_min


def sanitize_text(value: Any, max_len: int = 1500) -> str:
    """Redact potential secrets/tokens and bound message length for safe logging."""
    if value is None:
        return ""
    text = str(value)
    text = _SENSITIVE_PATTERN.sub(r"\1=***REDACTED***", text)
    if len(text) > max_len:
        return text[:max_len] + "... [truncated]"
    return text


def sanitize_dict(data: Any) -> Any:
    """Recursively redact sensitive keys from dictionaries/lists."""
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            key_lower = str(k).lower()
            if any(tok in key_lower for tok in ("key", "token", "secret", "password", "authorization")):
                cleaned[k] = "***REDACTED***"
            else:
                cleaned[k] = sanitize_dict(v)
        return cleaned
    if isinstance(data, list):
        return [sanitize_dict(item) for item in data[:25]]
    if isinstance(data, str):
        return sanitize_text(data, max_len=500)
    return data


def generate_request_id() -> str:
    """Create a short, readable correlation ID shared between frontend and backend."""
    return f"req-{uuid.uuid4().hex[:10]}"


def extract_failure_location(exc: Optional[BaseException] = None) -> str:
    """
    Identify the most relevant project source location (file:func:line)
    where a failure occurred, preferring project files over third-party libs.
    """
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
        rel = os.path.relpath(target.filename, _PROJECT_ROOT)
        return f"{rel}:{target.name}:{target.lineno}"
    except Exception:
        return "unknown"


def format_traceback(exc: Optional[BaseException] = None, max_len: int = 3000) -> str:
    """Extract sanitized traceback text for an exception."""
    try:
        if exc is not None:
            raw = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        else:
            raw = traceback.format_exc()
        if raw.strip() in ("", "NoneType: None"):
            return ""
        return sanitize_text(raw.strip(), max_len=max_len)
    except Exception:
        return ""


def _ensure_logs_dir() -> None:
    _LOGS_DIR.mkdir(parents=True, exist_ok=True)


def _is_within_retention(ts_str: str, cutoff: datetime) -> bool:
    """Check whether an ISO or log-formatted timestamp is newer than cutoff."""
    if not ts_str:
        return True
    try:
        dt = datetime.fromisoformat(ts_str.replace(" ", "T"))
        return dt >= cutoff
    except Exception:
        return True


def _write_rolling_text_log(log_file: Path, message: str) -> None:
    """
    Loguru sink maintaining a FIFO ring buffer of max_entries records
    and auto-expiring lines older than retention_minutes, with no lingering file handle.
    """
    max_entries, retention_minutes = get_retention_policy()
    cutoff = datetime.now() - timedelta(minutes=retention_minutes)

    with _WRITE_LOCK:
        try:
            _ensure_logs_dir()
            existing = log_file.read_text(encoding="utf-8") if log_file.exists() else ""
            combined_lines = existing.splitlines() + str(message).rstrip("\r\n").splitlines()

            # Group multi-line stack traces with their parent timestamped log record
            grouped: List[Tuple[str, List[str]]] = []
            for ln in combined_lines:
                m = _LOG_RECORD_START.match(ln)
                if m:
                    grouped.append((m.group(1), [ln]))
                elif grouped:
                    grouped[-1][1].append(ln)
                elif ln.strip():
                    grouped.append(("", [ln]))

            fresh = [rec_lines for ts, rec_lines in grouped if _is_within_retention(ts, cutoff)]
            trimmed = fresh[-max_entries:]
            out_text = "\n".join(line for rec in trimmed for line in rec)
            log_file.write_text((out_text + "\n") if out_text else "", encoding="utf-8")
        except Exception:
            pass


def setup_logging(
    layer: str = "backend",
    level: str = "INFO",
    max_entries: Optional[int] = None,
    retention_minutes: Optional[int] = None,
) -> None:
    """
    Configure Loguru console and rolling ring-buffer text log sinks cleanly
    for 'backend' or 'frontend'.
    """
    if max_entries is not None:
        os.environ["LOG_MAX_ENTRIES"] = str(max(1, int(max_entries)))
    if retention_minutes is not None:
        os.environ["LOG_RETENTION_MINUTES"] = str(max(1, int(retention_minutes)))

    if layer in _CONFIGURED_LAYERS:
        return

    _ensure_logs_dir()
    log_file = _BACKEND_LOG_FILE if layer == "backend" else _FRONTEND_LOG_FILE

    # Remove any old rotated archive files left from prior runs
    for old_archive in _LOGS_DIR.glob(f"{log_file.name}.*"):
        try:
            old_archive.unlink()
        except Exception:
            pass

    if not _CONFIGURED_LAYERS:
        logger.remove()
        logger.add(
            sys.stdout,
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
                "<level>{message}</level>"
            ),
            level=level.upper(),
        )

    logger.add(
        lambda msg, path=log_file: _write_rolling_text_log(path, msg),
        level="INFO",
        enqueue=False,
        filter=lambda record, target_layer=layer: (
            record["extra"].get("layer") in (None, target_layer)
        ),
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
            "{name}:{function}:{line} | req={extra[request_id]} | {message}"
        ),
    )
    logger.configure(extra={"request_id": "-", "layer": layer})
    _CONFIGURED_LAYERS.add(layer)


def _prune_events(entries: List[Dict[str, Any]], max_entries: int, retention_minutes: int) -> List[Dict[str, Any]]:
    """Filter out expired entries older than retention_minutes and keep newest max_entries."""
    cutoff = datetime.now() - timedelta(minutes=retention_minutes)
    fresh = [e for e in entries if _is_within_retention(e.get("timestamp", ""), cutoff)]
    return fresh[-max_entries:]


def record_event(
    *,
    layer: str,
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
    emit_loguru: bool = True,
) -> Dict[str, Any]:
    """
    Persist a structured diagnostic event answering WHEN, WHERE, and WHAT happened
    to logs/events.jsonl while enforcing FIFO rolling pruning (max entries + short TTL).
    """
    _ensure_logs_dir()
    lvl = level.upper()
    req_id = request_id or "-"
    max_entries, retention_minutes = get_retention_policy()

    entry: Dict[str, Any] = {
        "id": uuid.uuid4().hex[:12],
        "timestamp": datetime.now().isoformat(timespec="milliseconds"),
        "layer": layer,
        "level": lvl,
        "event": event,
        "request_id": req_id,
        "where": {
            "method": method or "",
            "endpoint": endpoint or "",
            "source": sanitize_text(source or "", max_len=200),
            "location": sanitize_text(location or "", max_len=250),
        },
        "what": {
            "message": sanitize_text(message, max_len=800),
            "status_code": status_code,
            "duration_ms": round(float(duration_ms), 2) if duration_ms is not None else None,
            "error_type": error_type or "",
            "detail": sanitize_dict(detail) if isinstance(detail, (dict, list)) else sanitize_text(detail, max_len=1200),
            "traceback": sanitize_text(tb or "", max_len=3000),
        },
    }

    with _WRITE_LOCK:
        try:
            existing: List[Dict[str, Any]] = []
            if _EVENTS_FILE.exists():
                for ln in _EVENTS_FILE.read_text(encoding="utf-8").splitlines():
                    if not ln.strip():
                        continue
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

    if emit_loguru:
        route_str = f"{method or ''} {endpoint or ''}".strip()
        where_parts = [p for p in [route_str, source, location] if p]
        where_str = " | ".join(where_parts) if where_parts else layer
        status_str = f"status={status_code}" if status_code is not None else ""
        dur_str = f"{duration_ms:.1f}ms" if duration_ms is not None else ""
        perf_str = " ".join(p for p in [status_str, dur_str] if p)
        perf_part = f" ({perf_str})" if perf_str else ""
        log_msg = f"[{layer.upper()}] {where_str}{perf_part} | {entry['what']['message']}"
        bound = logger.opt(depth=1).bind(request_id=req_id, layer=layer)
        if lvl in ("ERROR", "CRITICAL"):
            bound.error(log_msg)
        elif lvl == "WARNING":
            bound.warning(log_msg)
        else:
            bound.info(log_msg)

    return entry


def read_events(
    layer: Optional[str] = None,
    level: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> Dict[str, Any]:
    """
    Read active structured events (auto-pruning expired/excess logs to free space)
    and return newest-first entries, summary metrics, and retention metadata.
    """
    max_entries, retention_minutes = get_retention_policy()

    if not _EVENTS_FILE.exists():
        return {
            "events": [],
            "summary": {
                "total": 0,
                "errors": 0,
                "warnings": 0,
                "info": 0,
                "avg_latency_ms": 0.0,
            },
            "retention": {
                "max_entries": max_entries,
                "retention_minutes": retention_minutes,
            },
        }

    with _WRITE_LOCK:
        parsed: List[Dict[str, Any]] = []
        try:
            for ln in _EVENTS_FILE.read_text(encoding="utf-8").splitlines():
                if not ln.strip():
                    continue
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

    total_all = len(parsed)
    errors_all = sum(1 for e in parsed if e.get("level") in ("ERROR", "CRITICAL"))
    warnings_all = sum(1 for e in parsed if e.get("level") == "WARNING")
    info_all = sum(1 for e in parsed if e.get("level") == "INFO")
    latencies = [
        e["what"]["duration_ms"]
        for e in parsed
        if isinstance(e.get("what", {}).get("duration_ms"), (int, float))
    ]
    avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else 0.0

    filtered = list(reversed(parsed))
    if layer and layer.lower() != "all":
        filtered = [e for e in filtered if (e.get("layer") or "").lower() == layer.lower()]
    if level and level.lower() != "all":
        filtered = [e for e in filtered if (e.get("level") or "").lower() == level.lower()]
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            e
            for e in filtered
            if q in json.dumps(e, ensure_ascii=True).lower()
        ]

    return {
        "events": filtered[:limit],
        "summary": {
            "total": total_all,
            "errors": errors_all,
            "warnings": warnings_all,
            "info": info_all,
            "avg_latency_ms": avg_latency,
        },
        "retention": {
            "max_entries": max_entries,
            "retention_minutes": retention_minutes,
        },
    }


def clear_events() -> bool:
    """Clear structured event log and truncate log files cleanly."""
    with _WRITE_LOCK:
        try:
            for p in (_EVENTS_FILE, _BACKEND_LOG_FILE, _FRONTEND_LOG_FILE):
                if p.exists():
                    p.write_text("", encoding="utf-8")
            return True
        except Exception:
            return False
