import asyncio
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
from app.core.security_headers import security_headers
from app.modules.findings.workflow.api import router as audit_router
from app.modules.governance.api import router as governance_router
from app.modules.identity.api import router as identity_router
from app.modules.intelligence.anomalies.api import router as anomalies_router
from app.modules.intelligence.copilot.api import router as copilot_router
from app.modules.model_governance.api import router as model_governance_router
from app.modules.reporting.api import router as reporting_router
from app.modules.risk.controls.api import router as controls_router
from app.modules.risk.erm.api import router as erm_router

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()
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

    app = FastAPI(
        title="RiskLens AI API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if config.environment != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.environment != "production" else None,
    )
    app.state.settings = config
    app.add_exception_handler(HTTPException, http_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, internal_error)

    if config.environment == "development":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT"],
            allow_headers=["Accept", "Content-Type", "Authorization", "X-CSRF-Token"],
            expose_headers=["X-Request-ID"],
        )

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.request_id = str(uuid4())
        started = perf_counter()
        if (
            config.environment == "production"
            and request.url.scheme != "https"
            and request.url.path not in {"/api/v1/health", "/api/v1/ready"}
        ):
            from fastapi.responses import JSONResponse

            return JSONResponse(
                {"error": {"code": "https_required"}},
                status_code=400,
                headers=security_headers(config.environment, request.url.path),
            )
        path = request.url.path
        # Binary routes enforce their own streaming byte and time budgets.
        binary = request.method == "POST" and (
            path in {"/api/v1/copilot/documents", "/api/v1/data-quality/uploads"}
            or (path.startswith("/api/v1/audits/findings/") and path.endswith("/evidence"))
        )
        if request.method in {"POST", "PUT"} and not binary:
            small = path.startswith(
                ("/api/v1/auth/", "/api/v1/users", "/api/v1/model-governance/", "/api/v1/copilot/")
            )
            body_limit = 16384 if small else 256 * 1024
            # Bound before JSON parsing, including chunked requests with no Content-Length.
            payload = bytearray()
            try:
                async with asyncio.timeout(10):
                    async for chunk in request.stream():
                        if len(payload) + len(chunk) > body_limit:
                            from fastapi.responses import JSONResponse

                            return JSONResponse(
                                {"error": {"code": "body_too_large"}},
                                status_code=413,
                                headers=security_headers(config.environment, request.url.path),
                            )
                        payload.extend(chunk)
            except TimeoutError:
                from fastapi.responses import JSONResponse

                return JSONResponse(
                    {"error": {"code": "body_timeout"}},
                    status_code=408,
                    headers=security_headers(config.environment, request.url.path),
                )
            request._body = bytes(payload)

        try:
            response = await call_next(request)
        except Exception as exc:
            response = await internal_error(request, exc)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers.update(security_headers(config.environment, request.url.path))
        logger.info(
            "request_completed",
            extra={
                "request_id": request.state.request_id,
                "method": request.method,
                "actor_id": getattr(request.state, "actor_id", None),
                "actor_role": getattr(request.state, "actor_role", None),
                "route": getattr(request.scope.get("route"), "path", None),
                "status_code": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return response

    app.include_router(identity_router)
    app.include_router(router)
    app.include_router(controls_router)
    app.include_router(governance_router)
    app.include_router(anomalies_router)
    app.include_router(erm_router)
    app.include_router(audit_router)
    app.include_router(copilot_router)
    app.include_router(model_governance_router)
    app.include_router(reporting_router)
    return app
