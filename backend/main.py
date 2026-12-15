from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from contextlib import asynccontextmanager
import uvicorn
from loguru import logger
import time

from backend.config import get_settings
from backend.database.client import DatabaseManager
from backend.api.routes import router
from backend.services.reminder_scheduler import get_reminder_scheduler
from backend.utils.app_logger import (
    setup_logging,
    record_event,
    generate_request_id,
    extract_failure_location,
    format_traceback,
)

settings = get_settings()
setup_logging(
    layer="backend",
    level=settings.LOG_LEVEL,
    max_entries=settings.LOG_MAX_ENTRIES,
    retention_minutes=settings.LOG_RETENTION_MINUTES,
)

db_manager = DatabaseManager()


def _get_req_context(request: Request) -> tuple[str, str]:
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or generate_request_id()
    ui_source = getattr(request.state, "ui_source", None) or request.headers.get("X-UI-Source") or "direct_api"
    return req_id, ui_source


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events"""
    record_event(
        layer="backend",
        level="INFO",
        event="server_startup",
        message="Starting Task Manager Agent API",
        location="backend/main.py:lifespan",
    )
    await db_manager.initialize_schema()

    reminder_scheduler = get_reminder_scheduler()
    reminder_scheduler.start()

    yield

    record_event(
        layer="backend",
        level="INFO",
        event="server_shutdown",
        message="Shutting down Task Manager Agent API",
        location="backend/main.py:lifespan",
    )
    reminder_scheduler.stop()


app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

cors_origins = settings.get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=(cors_origins != ["*"]),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Log exact field-level validation failures with endpoint & UI caller context."""
    req_id, ui_source = _get_req_context(request)
    start_time = getattr(request.state, "start_time", None)
    dur_ms = (time.time() - start_time) * 1000 if start_time else None

    errors = exc.errors()
    fields = ", ".join(
        f"{'.'.join(str(p) for p in err.get('loc', []))}: {err.get('msg', '')}"
        for err in errors
    )
    request.state.incident_logged = True

    record_event(
        layer="backend",
        level="WARNING",
        event="validation_error",
        message=f"Request validation failed ({fields})",
        request_id=req_id,
        method=request.method,
        endpoint=request.url.path,
        status_code=422,
        duration_ms=dur_ms,
        source=ui_source,
        location="fastapi:RequestValidationError",
        error_type="RequestValidationError",
        detail=errors,
    )
    return JSONResponse(
        status_code=422,
        content={"detail": errors, "message": fields, "request_id": req_id},
        headers={"X-Request-ID": req_id},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Log structured 4xx/5xx HTTP exceptions explaining where, when, and why."""
    req_id, ui_source = _get_req_context(request)
    start_time = getattr(request.state, "start_time", None)
    dur_ms = (time.time() - start_time) * 1000 if start_time else None

    lvl = "ERROR" if exc.status_code >= 500 else "WARNING"
    request.state.incident_logged = True

    record_event(
        layer="backend",
        level=lvl,
        event="http_exception",
        message=f"HTTP {exc.status_code}: {exc.detail}",
        request_id=req_id,
        method=request.method,
        endpoint=request.url.path,
        status_code=exc.status_code,
        duration_ms=dur_ms,
        source=ui_source,
        location=extract_failure_location(exc),
        error_type=f"HTTPException({exc.status_code})",
        detail=exc.detail,
        tb=format_traceback(exc) if exc.status_code >= 500 else None,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "request_id": req_id},
        headers={"X-Request-ID": req_id},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch unhandled server exceptions with full source frame and traceback telemetry."""
    req_id, ui_source = _get_req_context(request)
    start_time = getattr(request.state, "start_time", None)
    dur_ms = (time.time() - start_time) * 1000 if start_time else None
    location = extract_failure_location(exc)
    tb_text = format_traceback(exc)
    request.state.incident_logged = True

    record_event(
        layer="backend",
        level="ERROR",
        event="unhandled_exception",
        message=f"{type(exc).__name__}: {exc}",
        request_id=req_id,
        method=request.method,
        endpoint=request.url.path,
        status_code=500,
        duration_ms=dur_ms,
        source=ui_source,
        location=location,
        error_type=type(exc).__name__,
        detail=str(exc),
        tb=tb_text,
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": str(exc),
            "error_type": type(exc).__name__,
            "where": location,
            "request_id": req_id,
        },
        headers={"X-Request-ID": req_id},
    )


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Assign X-Request-ID, time every endpoint, and persist audit diagnostics."""
    start_time = time.time()
    req_id = request.headers.get("X-Request-ID") or generate_request_id()
    ui_source = request.headers.get("X-UI-Source") or "direct_api"
    request.state.request_id = req_id
    request.state.ui_source = ui_source
    request.state.start_time = start_time
    request.state.incident_logged = False

    with logger.contextualize(request_id=req_id, layer="backend"):
        try:
            response = await call_next(request)
        except Exception as exc:
            dur_ms = (time.time() - start_time) * 1000
            location = extract_failure_location(exc)
            record_event(
                layer="backend",
                level="ERROR",
                event="middleware_exception",
                message=f"Unhandled error in {request.method} {request.url.path}: {exc}",
                request_id=req_id,
                method=request.method,
                endpoint=request.url.path,
                status_code=500,
                duration_ms=dur_ms,
                source=ui_source,
                location=location,
                error_type=type(exc).__name__,
                detail=str(exc),
                tb=format_traceback(exc),
            )
            return JSONResponse(
                status_code=500,
                content={
                    "detail": str(exc),
                    "error_type": type(exc).__name__,
                    "where": location,
                    "request_id": req_id,
                },
                headers={"X-Request-ID": req_id},
            )

    process_time = time.time() - start_time
    dur_ms = process_time * 1000
    response.headers["X-Process-Time"] = f"{process_time:.4f}"
    response.headers["X-Request-ID"] = req_id

    path = request.url.path
    is_noisy_poll = path in ("/api/v1/health", "/api/v1/logs", "/api/v1/agent/prompt-version")
    if not getattr(request.state, "incident_logged", False):
        if response.status_code >= 500:
            lvl, evt = "ERROR", "http_5xx"
        elif response.status_code >= 400:
            lvl, evt = "WARNING", "http_4xx"
        elif dur_ms >= 1500:
            lvl, evt = "WARNING", "slow_endpoint"
        else:
            lvl, evt = "INFO", "http_request"

        if (not is_noisy_poll) or lvl != "INFO":
            record_event(
                layer="backend",
                level=lvl,
                event=evt,
                message=f"{request.method} {path} completed with HTTP {response.status_code}",
                request_id=req_id,
                method=request.method,
                endpoint=path,
                status_code=response.status_code,
                duration_ms=dur_ms,
                source=ui_source,
                location="backend/api/routes.py",
            )

    return response


app.include_router(router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Task Manager Agent API",
        "version": settings.API_VERSION,
        "docs": "/docs",
    }


@app.get("/health")
async def root_health():
    """Root liveness endpoint for Render / Hugging Face Spaces health probes."""
    return {
        "status": "healthy",
        "version": settings.API_VERSION,
    }


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=True if settings.DEBUG else False,
        log_level=settings.LOG_LEVEL.lower(),
    )
