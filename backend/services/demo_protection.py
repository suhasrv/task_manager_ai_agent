"""Demo protection utilities: per-session chat rate limiter and clean starter data reset."""

import threading
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from backend.models.schemas import TaskCreate, TaskPriority, TaskStatus


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by session ID or IP."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 3600):
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1, int(window_seconds))
        self._lock = threading.Lock()
        self._hits: Dict[str, List[float]] = {}

    def _prune_locked(self, key: str, now: float) -> List[float]:
        cutoff = now - self.window_seconds
        recent = [ts for ts in self._hits.get(key, []) if ts > cutoff]
        if recent:
            self._hits[key] = recent
        else:
            self._hits.pop(key, None)
        return recent

    def check_and_consume(
        self, key: str, now: Optional[float] = None
    ) -> Tuple[bool, int, int]:
        """
        Attempt to consume 1 quota unit for `key`.
        Returns (allowed, remaining_after, retry_after_seconds).
        """
        ts = time.time() if now is None else float(now)
        norm_key = (key or "anonymous").strip() or "anonymous"
        with self._lock:
            recent = self._prune_locked(norm_key, ts)
            if len(recent) >= self.max_requests:
                oldest = recent[0]
                retry_after = max(1, int((oldest + self.window_seconds) - ts) + 1)
                return False, 0, retry_after
            recent.append(ts)
            self._hits[norm_key] = recent
            remaining = max(0, self.max_requests - len(recent))
            return True, remaining, 0

    def get_status(self, key: str, now: Optional[float] = None) -> Dict[str, int]:
        """Return current quota usage and remaining count for `key` without consuming."""
        ts = time.time() if now is None else float(now)
        norm_key = (key or "anonymous").strip() or "anonymous"
        with self._lock:
            recent = self._prune_locked(norm_key, ts)
            used = len(recent)
            remaining = max(0, self.max_requests - used)
            reset_seconds = (
                max(0, int((recent[0] + self.window_seconds) - ts) + 1) if recent else 0
            )
            return {
                "limit": self.max_requests,
                "used": used,
                "remaining": remaining,
                "window_seconds": self.window_seconds,
                "reset_seconds": reset_seconds,
            }

    def reset(self, key: Optional[str] = None) -> None:
        """Reset rate-limit state for one key or all keys."""
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


def _starter_demo_tasks(now: Optional[datetime] = None) -> List[TaskCreate]:
    """Curated realistic starter dataset restored by the Reset Demo Data action."""
    base = now or datetime.now()
    return [
        TaskCreate(
            title="Audit PostgreSQL slow query indexes",
            description="Inspect EXPLAIN ANALYZE plans for high-latency task search queries and add composite indexes.",
            priority=TaskPriority.URGENT,
            due_date=base + timedelta(hours=6),
            estimated_hours=2.5,
            tags=["database", "performance"],
        ),
        TaskCreate(
            title="Prepare architecture slides for stakeholder review",
            description="Summarize LangGraph orchestration, NVIDIA NIM 3-tier failover, and Phase A/B benchmark metrics.",
            priority=TaskPriority.HIGH,
            due_date=base + timedelta(days=1, hours=4),
            estimated_hours=3.0,
            tags=["presentation", "ai"],
        ),
        TaskCreate(
            title="Implement OAuth2 session refresh hardening",
            description="Review token expiry edge cases and add integration tests for expired refresh tokens.",
            priority=TaskPriority.HIGH,
            due_date=base + timedelta(days=2),
            estimated_hours=4.0,
            tags=["security", "auth"],
        ),
        TaskCreate(
            title="Tune ChromaDB semantic search relevance threshold",
            description="Compare cosine distance cutoffs against held-out natural language queries.",
            priority=TaskPriority.MEDIUM,
            due_date=base + timedelta(days=3),
            estimated_hours=1.5,
            tags=["search", "embeddings"],
        ),
        TaskCreate(
            title="Update deployment environment checklist",
            description="Verify CORS origins, demo chat rate caps, and read-only health endpoints before publishing.",
            priority=TaskPriority.LOW,
            due_date=base + timedelta(days=5),
            estimated_hours=1.0,
            tags=["devops", "docs"],
        ),
    ]


async def reset_demo_workspace(task_service: Any) -> Dict[str, Any]:
    """Delete existing demo rows cleanly across Supabase + ChromaDB and reseed curated tasks."""
    existing = await task_service.list_tasks(limit=250)
    deleted_count = 0
    for row in existing:
        tid = row.get("id")
        if tid and await task_service.delete_task(str(tid)):
            deleted_count += 1

    created: List[Dict[str, Any]] = []
    for item in _starter_demo_tasks():
        res = await task_service.create_task(item)
        if res:
            created.append(res)

    if len(created) >= 2:
        try:
            await task_service.update_task(
                created[2]["id"],
                {"status": TaskStatus.IN_PROGRESS},
            )
        except Exception as exc:
            logger.warning(f"Demo starter status adjustment skipped: {exc}")

    return {
        "deleted": deleted_count,
        "seeded": len(created),
        "tasks": await task_service.list_tasks(limit=50),
    }
