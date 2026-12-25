"""FastAPI application entry point: `uvicorn app.main:app`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import checks, health, status
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import get_settings
from app.core.errors import RequestIdMiddleware, install_error_handlers
from app.jobs.queue import JobQueue


def create_app(job_queue: JobQueue | None = None) -> FastAPI:
    """Build the app. Tests pass their own job_queue; production uses Procrastinate."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if job_queue is not None:
            app.state.job_queue = job_queue
            yield
            return
        from app.jobs import worker
        from app.jobs.app import app as jobs_app
        from app.jobs.queue import ProcrastinateQueue

        async with jobs_app.open_async():
            app.state.job_queue = ProcrastinateQueue()
            await worker.queue_startup_maintenance()
            if settings.run_worker_in_api:
                async with worker.worker_in_background():
                    yield
            else:
                yield

    app = FastAPI(
        title="HireSafe API",
        version="0.3.0",
        lifespan=lifespan,
        # The interactive docs are for development only.
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    # The last one added runs first: request ID and headers, then CORS, then the size limit.
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Deletion-Token"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(RequestIdMiddleware, https_only=settings.is_production)
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(checks.router)
    app.include_router(status.router)
    return app


app = create_app()
