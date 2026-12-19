from __future__ import annotations

import logging
import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import Settings
from app.logging_config import request_id_ctx, setup_logging
from app.services.workspace import Workspace

logger = logging.getLogger("meridian")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    setup_logging(settings.log_level)
    app = FastAPI(title="Meridian", version="1.0.0")
    app.state.workspace = Workspace(settings)
    app.state.workspace.ensure_seed()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list() or ["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def bind_request(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid4().hex[:12]
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["x-request-id"] = request_id
            return response
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            workspace = getattr(request.app.state, "workspace", None)
            if workspace is not None:
                workspace.metrics.requests += 1
            logger.info(
                "request",
                extra={
                    "event_data": {
                        "method": request.method,
                        "path": request.url.path,
                        "status": status,
                        "latency_ms": elapsed_ms,
                    }
                },
            )
            request_id_ctx.reset(token)

    @app.exception_handler(Exception)
    async def unhandled(_request: Request, exc: Exception):
        if isinstance(exc, HTTPException):
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        logger.exception("unhandled error")
        return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server."})

    app.include_router(router)
    static_dir = settings.resolved_static_dir()
    if static_dir is not None:
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="web")
    return app


app = create_app()
