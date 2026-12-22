"""Offer checks: create, read, delete and give feedback."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.schemas import (
    CheckResponse,
    CreateCheckRequest,
    CreateCheckResponse,
    FeedbackRequest,
    FeedbackResponse,
)
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.rate_limit import limit_deletes, limit_feedback, limit_new_check, limit_reads
from app.db.models import Check, Feedback
from app.db.session import get_session
from app.extraction.language import detect_language
from app.extraction.masking import mask_text
from app.jobs.queue import JobQueue
from app.report.models import Report
from app.rules.config import load_ruleset

router = APIRouter(prefix="/v1/checks", tags=["checks"])

PRIVATE_HEADERS = {"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store"}
_NOT_FOUND = ApiError(404, "not_found", "We couldn't find this check. It may have been deleted.")


def get_job_queue(request: Request) -> JobQueue:
    queue: JobQueue = request.app.state.job_queue
    return queue


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _load(session: Session, check_id: uuid.UUID) -> Check:
    check = session.get(Check, check_id)
    # An expired report is gone at once, even before the hourly retention task deletes it.
    if check is None or check.expires_at <= datetime.now(UTC):
        raise _NOT_FOUND
    return check


def _save_new_check(session: Session, check: Check) -> None:
    session.add(check)
    session.commit()


@router.post("", status_code=202, response_model=CreateCheckResponse, responses={429: {}})
async def create_check(
    body: CreateCheckRequest,
    request: Request,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    queue: Annotated[JobQueue, Depends(get_job_queue)],
) -> CreateCheckResponse:
    settings = get_settings()
    text = body.text.strip()
    if len(text) < settings.min_offer_chars:
        raise ApiError(422, "text_too_short", "Paste the full offer message so we can check it.")
    if len(text) > settings.max_offer_chars:
        raise ApiError(
            422,
            "text_too_long",
            f"This is too long. Paste at most {settings.max_offer_chars:,} characters.",
        )
    # Counted only for a text we can check, so a mistake doesn't use one up.
    await run_in_threadpool(limit_new_check, request, session)
    # Mask here, so the raw text is never stored or queued.
    masked = mask_text(text).text
    token = secrets.token_urlsafe(32)
    check = Check(
        id=uuid.uuid4(),
        status="queued",
        source_type="text",
        deletion_token_hash=hash_token(token),
        ruleset_version=load_ruleset().version,
        masked_text=masked,
        language=detect_language(masked),
        expires_at=datetime.now(UTC) + timedelta(days=settings.report_retention_days),
    )
    # Database work is blocking, so run it off the event loop.
    await run_in_threadpool(_save_new_check, session, check)
    await queue.enqueue(check.id)
    response.headers.update(PRIVATE_HEADERS)
    response.headers["Location"] = f"/v1/checks/{check.id}"
    return CreateCheckResponse(id=check.id, status="queued", deletion_token=token)


@router.get(
    "/{check_id}",
    response_model=CheckResponse,
    responses={404: {}, 429: {}},
    dependencies=[Depends(limit_reads)],
)
def get_check(
    check_id: uuid.UUID, response: Response, session: Annotated[Session, Depends(get_session)]
) -> CheckResponse:
    check = _load(session, check_id)
    response.headers.update(PRIVATE_HEADERS)
    return CheckResponse(
        id=check.id,
        status=check.status,
        created_at=check.created_at,
        expires_at=check.expires_at,
        report=Report.model_validate(check.report) if check.report else None,
        error_code=check.error_code,
    )


@router.delete(
    "/{check_id}",
    status_code=204,
    responses={403: {}, 404: {}, 429: {}},
    dependencies=[Depends(limit_deletes)],
)
def delete_check(
    check_id: uuid.UUID,
    session: Annotated[Session, Depends(get_session)],
    x_deletion_token: Annotated[str, Header()],
) -> Response:
    check = _load(session, check_id)
    if not hmac.compare_digest(hash_token(x_deletion_token), check.deletion_token_hash):
        raise ApiError(403, "invalid_token", "This deletion link is not valid for this check.")
    session.delete(check)
    session.commit()
    return Response(status_code=204, headers=PRIVATE_HEADERS)


@router.post(
    "/{check_id}/feedback",
    status_code=201,
    response_model=FeedbackResponse,
    responses={404: {}, 429: {}},
    dependencies=[Depends(limit_feedback)],
)
def give_feedback(
    check_id: uuid.UUID, body: FeedbackRequest, session: Annotated[Session, Depends(get_session)]
) -> FeedbackResponse:
    _load(session, check_id)
    comment = (
        mask_text(body.comment.strip()).text if body.comment and body.comment.strip() else None
    )
    session.add(Feedback(check_id=check_id, verdict=body.verdict, comment=comment))
    session.commit()
    return FeedbackResponse(status="saved")
