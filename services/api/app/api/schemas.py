"""Request and response bodies for /v1/checks."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.report.models import Report

CheckStatus = Literal["queued", "running", "partial", "complete", "failed"]


class CreateCheckRequest(BaseModel):
    # Hard cap; the friendly length limits are checked in the route.
    text: str = Field(max_length=100_000)


class CreateCheckResponse(BaseModel):
    id: uuid.UUID
    status: CheckStatus
    # Shown once. Keep it to delete the check later; the server stores only its hash.
    deletion_token: str


class CheckResponse(BaseModel):
    id: uuid.UUID
    status: CheckStatus
    created_at: datetime
    expires_at: datetime
    report: Report | None
    error_code: str | None


class FeedbackRequest(BaseModel):
    verdict: Literal["correct", "wrong", "unsure"]
    comment: str | None = Field(default=None, max_length=1000)


class FeedbackResponse(BaseModel):
    status: Literal["saved"]
