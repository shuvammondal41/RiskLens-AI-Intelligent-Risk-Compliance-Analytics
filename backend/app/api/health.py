from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import SCHEMA_REVISION, get_session
from app.core.errors import error_response

router = APIRouter(prefix="/api/v1", tags=["Operations"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: Literal["risklens-api"] = "risklens-api"


class ReadyResponse(BaseModel):
    status: Literal["ready"] = "ready"


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness only: does not claim that dependencies are ready."""
    return HealthResponse()


@router.get("/ready", response_model=ReadyResponse, responses={503: {"description": "Not ready"}})
def ready(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> ReadyResponse | JSONResponse:
    try:
        session.execute(text("SELECT 1"))
        vector = session.scalar(
            text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        )
        revision = session.scalar(text("SELECT version_num FROM alembic_version"))
    except SQLAlchemyError:
        return error_response(request, 503, "not_ready", "Service is not ready")
    if not vector or revision != SCHEMA_REVISION:
        return error_response(request, 503, "not_ready", "Service is not ready")
    return ReadyResponse()
