"""Analyse one stored check. Safe to run more than once for the same check."""

import logging
import uuid
from typing import Literal

from sqlalchemy.orm import Session, sessionmaker

from app.analysis import analyze
from app.db.models import Check
from app.llm.base import LLMClient
from app.llm.guard import Guard

logger = logging.getLogger(__name__)

FINISHED = {"partial", "complete", "failed"}
Outcome = Literal["missing", "already_finished", "partial", "complete", "failed"]


def process_check(
    check_id: uuid.UUID,
    session_factory: sessionmaker[Session],
    llm: LLMClient | None,
    guard: Guard | None = None,
) -> Outcome:
    with session_factory() as session:
        check = session.get(Check, check_id)
        if check is None:
            # Deleted by the student before the worker got to it.
            return "missing"
        if check.status in FINISHED:
            return "already_finished"
        check.status = "running"
        session.commit()
        try:
            result = analyze(check.masked_text or "", llm, guard=guard)
        except Exception as exc:
            # Log the error type and ID only: never the offer text.
            logger.error("Check %s failed: %s", check_id, type(exc).__name__)
            check.status = "failed"
            check.error_code = "analysis_failed"
            session.commit()
            return "failed"
        report = result.report
        check.report = report.model_dump(mode="json")
        check.ruleset_version = report.ruleset_version
        check.status = "partial" if report.partial else "complete"
        session.commit()
        logger.info("Check %s finished: %s", check_id, check.status)
        return "partial" if report.partial else "complete"
