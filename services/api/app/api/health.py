"""Liveness and readiness endpoints."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import error_response
from app.db.session import get_session

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


@router.get("/health")
def health() -> HealthResponse:
    """The process is up. Does not touch the database."""
    return HealthResponse(status="ok")


@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={503: {"description": "Database not reachable"}},
)
def ready(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> HealthResponse | JSONResponse:
    """The API can serve requests: the database answers a simple query."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return error_response(request, 503, "not_ready", "The database is not reachable.")
    return HealthResponse(status="ok")
