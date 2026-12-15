"""Opt-in Langfuse v5 callback instrumentation for LangGraph."""

import os
import threading
from typing import Any, Dict, List, Optional

from loguru import logger

_CLIENT_LOCK = threading.Lock()
_CLIENT_INITIALIZED = False


def is_langfuse_enabled(settings: Any, force_enable: Optional[bool] = None) -> bool:
    """Return True only when tracing is enabled and Langfuse credentials exist."""
    enabled = (
        bool(force_enable)
        if force_enable is not None
        else bool(getattr(settings, "LANGFUSE_TRACING_ENABLED", False))
    )
    if not enabled:
        return False

    public_key = (
        getattr(settings, "LANGFUSE_PUBLIC_KEY", "")
        or os.getenv("LANGFUSE_PUBLIC_KEY", "")
    ).strip()
    secret_key = (
        getattr(settings, "LANGFUSE_SECRET_KEY", "")
        or os.getenv("LANGFUSE_SECRET_KEY", "")
    ).strip()
    return bool(public_key and secret_key)


def _ensure_langfuse_client(settings: Any) -> Optional[Any]:
    """Lazily initialize the Langfuse singleton client once per process."""
    global _CLIENT_INITIALIZED

    public_key = (
        getattr(settings, "LANGFUSE_PUBLIC_KEY", "")
        or os.getenv("LANGFUSE_PUBLIC_KEY", "")
    ).strip()
    secret_key = (
        getattr(settings, "LANGFUSE_SECRET_KEY", "")
        or os.getenv("LANGFUSE_SECRET_KEY", "")
    ).strip()
    base_url = (
        getattr(settings, "LANGFUSE_BASE_URL", "")
        or os.getenv("LANGFUSE_BASE_URL", "")
        or "https://cloud.langfuse.com"
    ).strip()

    if not public_key or not secret_key:
        return None

    with _CLIENT_LOCK:
        os.environ.setdefault("LANGFUSE_PUBLIC_KEY", public_key)
        os.environ.setdefault("LANGFUSE_SECRET_KEY", secret_key)
        os.environ.setdefault("LANGFUSE_BASE_URL", base_url)
        try:
            from langfuse import Langfuse, get_client

            if not _CLIENT_INITIALIZED:
                Langfuse(
                    public_key=public_key,
                    secret_key=secret_key,
                    base_url=base_url,
                )
                _CLIENT_INITIALIZED = True
            return get_client()
        except Exception as exc:
            logger.warning(f"Langfuse client initialization skipped: {exc}")
            return None


def build_langfuse_invoke_config(
    *,
    settings: Any,
    prompt_version: str,
    model_provider: str,
    model_id: str,
    tier: str,
    force_enable: Optional[bool] = None,
    extra_tags: Optional[List[str]] = None,
    extra_metadata: Optional[Dict[str, Any]] = None,
    trace_name: str = "task-manager-agent",
) -> Dict[str, Any]:
    """
    Build LangChain/LangGraph runnable config with Langfuse CallbackHandler,
    prompt_version + model_provider tags, and structured metadata.
    Returns {} when tracing is disabled or unconfigured.
    """
    if not is_langfuse_enabled(settings, force_enable=force_enable):
        return {}

    client = _ensure_langfuse_client(settings)
    if client is None:
        return {}

    try:
        from langfuse.langchain import CallbackHandler

        public_key = (
            getattr(settings, "LANGFUSE_PUBLIC_KEY", "")
            or os.getenv("LANGFUSE_PUBLIC_KEY", "")
        ).strip()
        handler = CallbackHandler(public_key=public_key or None)
    except Exception as exc:
        logger.warning(f"Langfuse CallbackHandler unavailable: {exc}")
        return {}

    tags: List[str] = [
        f"prompt_version:{prompt_version}",
        f"model_provider:{model_provider}",
    ]
    if extra_tags:
        for tag in extra_tags:
            tag_s = str(tag).strip()
            if tag_s and tag_s not in tags:
                tags.append(tag_s)

    metadata: Dict[str, Any] = {
        "prompt_version": prompt_version,
        "model_provider": model_provider,
        "model_id": model_id,
        "tier": tier,
        "langfuse_tags": tags,
        "langfuse_trace_name": trace_name,
    }
    if extra_metadata:
        metadata.update(extra_metadata)

    return {
        "callbacks": [handler],
        "tags": tags,
        "metadata": metadata,
        "run_name": trace_name,
    }


def invoke_traced_graph(
    graph: Any,
    initial_state: Dict[str, Any],
    invoke_config: Optional[Dict[str, Any]] = None,
    *,
    prompt_version: Optional[str] = None,
) -> Dict[str, Any]:
    """Invoke compiled LangGraph with optional Langfuse callback & attribute propagation."""
    if not invoke_config:
        return graph.invoke(initial_state)

    try:
        from langfuse import propagate_attributes

        tags = list(invoke_config.get("tags") or [])
        with propagate_attributes(version=prompt_version, tags=tags or None):
            return graph.invoke(initial_state, config=invoke_config)
    except ImportError:
        return graph.invoke(initial_state, config=invoke_config)


def flush_langfuse() -> None:
    """Flush queued Langfuse telemetry spans if initialized."""
    if not _CLIENT_INITIALIZED:
        return
    try:
        from langfuse import get_client

        get_client().flush()
    except Exception as exc:
        logger.warning(f"Langfuse flush skipped: {exc}")
