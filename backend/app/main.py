import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.api.health import router
from app.core.config import Settings
from app.core.database import create_database
from app.core.errors import http_error, internal_error, validation_error
from app.core.logging import configure_logging
from app.modules.findings.workflow.api import router as audit_router
from app.modules.governance.api import router as governance_router
from app.modules.intelligence.anomalies.api import router as anomalies_router
from app.modules.risk.controls.api import router as controls_router
from app.modules.risk.erm.api import router as erm_router

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()  # type: ignore[call-arg]
    configure_logging(config.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_database(config)
        app.state.engine = engine
        app.state.session_factory = sessionmaker(engine, expire_on_commit=False)
        logger.info("application_started")
        try:
            yield
        finally:
            engine.dispose()
            logger.info("application_stopped")

    app = FastAPI(title="RiskLens AI API", version="0.1.0", lifespan=lifespan)
    app.add_exception_handler(HTTPException, http_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, internal_error)

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid4())
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            response = await internal_error(request, exc)
        response.headers["X-Request-ID"] = request.state.request_id
        logger.info(
            "request_completed",
            extra={
                "request_id": request.state.request_id,
                "method": request.method,
                "status_code": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins if config.environment == "development" else [],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["Accept", "Content-Type", "Authorization"],
        expose_headers=["X-Request-ID"],
    )
    app.include_router(router)
    app.include_router(controls_router)
    app.include_router(governance_router)
    app.include_router(anomalies_router)
    app.include_router(erm_router)
    app.include_router(audit_router)
    return app
