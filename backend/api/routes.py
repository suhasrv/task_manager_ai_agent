from fastapi import APIRouter, HTTPException, Query, Body, Response, Request
from typing import List, Optional
from datetime import datetime
from functools import lru_cache
from backend.models.schemas import (
    TaskCreate, TaskResponse, TaskUpdate, TaskStatus, TaskPriority
)
from backend.config import get_settings
from backend.services.demo_protection import SlidingWindowRateLimiter, reset_demo_workspace
from backend.services.task_service import TaskService
from backend.agents.task_agent import TaskManagerAgent
from backend.utils.app_logger import (
    record_event,
    read_events,
    clear_events,
    extract_failure_location,
    format_traceback,
)
from loguru import logger

router = APIRouter(prefix="/api/v1", tags=["tasks"])
task_service = TaskService()

# Lazy initialization of agent to avoid import-time errors
_agent = None

def get_agent():
    global _agent
    if _agent is None:
        _agent = TaskManagerAgent()
    return _agent

# Cache for frequently accessed data
_response_cache = {}
_chat_rate_limiter = SlidingWindowRateLimiter(
    max_requests=get_settings().DEMO_CHAT_RATE_LIMIT_PER_HOUR,
    window_seconds=3600,
)


def _session_rate_key(http_request: Request) -> str:
    """Resolve stable per-session rate-limit key from header or client IP."""
    sess = (http_request.headers.get("X-Session-ID") or "").strip()
    if sess:
        return sess
    if http_request.client and http_request.client.host:
        return f"ip:{http_request.client.host}"
    return "anonymous"

# ============================================================================
# TASK CRUD ENDPOINTS
# ============================================================================

@router.post("/tasks", response_model=TaskResponse, status_code=201)
async def create_task(task: TaskCreate, response: Response) -> TaskResponse:
    """Create a new task"""
    try:
        result = await task_service.create_task(task)
        if not result:
            logger.error("Task creation returned None")
            raise HTTPException(status_code=500, detail="Task creation failed: No data returned from database")
        
        # Clear cache when new task is created
        _response_cache.clear()
        
        # Add cache control headers
        response.headers["Cache-Control"] = "no-cache"
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error creating task: {error_msg}")
        # Only log full traceback in debug mode
        if get_settings().DEBUG:
            logger.exception("Full traceback:")
        raise HTTPException(status_code=500, detail=error_msg)

@router.get("/tasks", response_model=List[TaskResponse])
async def list_tasks(
    response: Response,
    status: Optional[TaskStatus] = Query(None),
    priority: Optional[TaskPriority] = Query(None),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0)
) -> List[TaskResponse]:
    """List all tasks with optional filtering - optimized with caching"""
    try:
        # Create cache key
        cache_key = f"tasks_{status}_{priority}_{limit}_{offset}"
        
        # Check cache (simple in-memory cache for frequently accessed data)
        # In production, use Redis or similar
        if cache_key in _response_cache:
            cached_data, cached_time = _response_cache[cache_key]
            # Cache for 5 seconds
            if (datetime.now().timestamp() - cached_time) < 5:
                response.headers["X-Cache"] = "HIT"
                return cached_data
        
        results = await task_service.list_tasks(
            status=status.value if status else None,
            priority=priority.value if priority else None,
            limit=limit,
            offset=offset
        )
        
        # Cache the results
        _response_cache[cache_key] = (results, datetime.now().timestamp())
        response.headers["X-Cache"] = "MISS"
        
        # Add cache control headers
        response.headers["Cache-Control"] = "public, max-age=5"
        
        return results
    except Exception as e:
        logger.error(f"Error listing tasks: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str) -> TaskResponse:
    """Get a specific task"""
    result = await task_service.get_task(task_id)
    if not result:
        raise HTTPException(status_code=404, detail="Task not found")
    return result

@router.patch("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(task_id: str, task_update: TaskUpdate) -> TaskResponse:
    """Update a task"""
    try:
        result = await task_service.update_task(task_id, task_update)
        if not result:
            raise HTTPException(status_code=404, detail="Task not found")
        return result
    except Exception as e:
        logger.error(f"Error updating task: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: str, response: Response):
    """Delete a task"""
    success = await task_service.delete_task(task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Clear cache when task is deleted
    _response_cache.clear()
    response.headers["Cache-Control"] = "no-cache"
    
    return None

# ============================================================================
# AI AGENT ENDPOINTS
# ============================================================================

@router.post("/agent/chat")
async def agent_chat(http_request: Request, response: Response, request: dict = Body(...)):
    """Chat with the AI Task Manager Agent (subject to hourly per-session demo cap)."""
    req_id = getattr(http_request.state, "request_id", None)
    ui_source = getattr(http_request.state, "ui_source", "agent_chat")
    session_key = _session_rate_key(http_request)
    allowed, remaining, retry_after = _chat_rate_limiter.check_and_consume(session_key)
    response.headers["X-RateLimit-Limit"] = str(_chat_rate_limiter.max_requests)
    response.headers["X-RateLimit-Remaining"] = str(remaining)

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Demo chat limit reached ({_chat_rate_limiter.max_requests} chats/hour per session). "
                f"Try again in {retry_after}s."
            ),
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(_chat_rate_limiter.max_requests),
                "X-RateLimit-Remaining": "0",
            },
        )

    try:
        message = request.get("message", "")
        if not message:
            raise HTTPException(status_code=400, detail="Message is required")
        
        conversation_history = request.get("history", [])
        
        agent = get_agent()
        result = await agent.process_user_input(message, conversation_history=conversation_history)
        result["demo_quota"] = _chat_rate_limiter.get_status(session_key)
        
        if result.get("status") == "error":
            err_detail = result.get("error") or result.get("output") or "Unknown agent failure"
            record_event(
                layer="backend",
                level="ERROR",
                event="agent_execution_error",
                message=f"Agent execution returned error: {err_detail}",
                request_id=req_id,
                method="POST",
                endpoint="/api/v1/agent/chat",
                status_code=200,
                source=ui_source,
                location="backend/agents/task_agent.py:process_user_input",
                error_type="AgentError",
                detail={"prompt_preview": message[:160], "result": result},
            )
            return result
        
        return result
    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        location = extract_failure_location(e)
        record_event(
            layer="backend",
            level="ERROR",
            event="agent_chat_exception",
            message=f"Agent endpoint crashed: {error_msg}",
            request_id=req_id,
            method="POST",
            endpoint="/api/v1/agent/chat",
            status_code=500,
            source=ui_source,
            location=location,
            error_type=type(e).__name__,
            detail=error_msg,
            tb=format_traceback(e),
        )
        return {
            "status": "error",
            "error": error_msg,
            "where": location,
            "request_id": req_id,
            "output": f"I encountered an error processing your request: {error_msg}",
            "timestamp": datetime.now().isoformat()
        }

@router.get("/agent/summary")
async def get_summary():
    """Get AI-generated task summary"""
    agent = get_agent()
    result = await agent.get_task_summary()
    return result

@router.get("/agent/next-task")
async def get_next_task():
    """Get AI recommendation for next task"""
    agent = get_agent()
    result = await agent.suggest_next_task()
    return result

@router.get("/agent/prompt-version")
async def get_prompt_version():
    """Get current agent prompt version, active model, and available versions"""
    from backend.agents.prompts.registry import PromptRegistry
    agent = get_agent()
    active_model = getattr(agent.settings, "NVIDIA_MODEL", None) or agent.settings.LLM_MODEL
    return {
        "active_version": agent.prompt_version,
        "available_versions": PromptRegistry.list_versions(),
        "orchestration": "LangGraph StateGraph",
        "model": active_model,
    }

@router.get("/agent/quota")
async def get_agent_quota(http_request: Request):
    """Get remaining hourly AI chat quota for the current session."""
    return _chat_rate_limiter.get_status(_session_rate_key(http_request))


@router.post("/demo/reset")
async def reset_demo_endpoint():
    """Reset workspace tasks and ChromaDB embeddings to curated demo starter data."""
    _response_cache.clear()
    result = await reset_demo_workspace(task_service)
    return {"status": "reset", **result}


@router.get("/agent/eval-summary")
async def get_eval_summary():
    """Get prompt version score history and latest benchmark metrics"""
    import os
    import json
    eval_log_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "evals", "prompt_version_log.json")
    if os.path.exists(eval_log_path):
        try:
            with open(eval_log_path, "r", encoding="utf-8") as f:
                return {"eval_history": json.load(f)}
        except Exception as e:
            return {"eval_history": [], "error": str(e)}
    return {"eval_history": []}

# ============================================================================
# SEARCH ENDPOINT
# ============================================================================

@router.get("/search")
async def search_tasks(q: str = Query(..., min_length=1)):
    """Semantic search for tasks with stale embedding pruning and hydrated task records"""
    return await task_service.search_tasks_with_sync(q)

# ============================================================================
# HEALTH CHECK
# ============================================================================

@router.get("/health")
async def health_check():
    """API health check"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    }

# ============================================================================
# SYSTEM LOGS & DIAGNOSTICS ENDPOINTS
# ============================================================================

@router.get("/logs")
async def get_system_logs(
    layer: Optional[str] = Query(None, description="Filter by layer: backend or frontend"),
    level: Optional[str] = Query(None, description="Filter by severity: INFO, WARNING, ERROR"),
    search: Optional[str] = Query(None, description="Search substring in endpoint, message, or request_id"),
    limit: int = Query(100, ge=1, le=500)
):
    """Retrieve structured backend and frontend endpoint logs for diagnostics."""
    return read_events(layer=layer, level=level, search=search, limit=limit)

@router.delete("/logs")
async def purge_system_logs():
    """Clear structured event log and log files."""
    cleared = clear_events()
    return {"cleared": cleared}