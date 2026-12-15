"""Database models. Mirrors the Alembic migrations in alembic/versions."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Check(Base):
    """One offer check. Only the masked text is stored; the raw text never is."""

    __tablename__ = "checks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'partial', 'complete', 'failed')",
            name="ck_checks_status",
        ),
        CheckConstraint("source_type IN ('text', 'upload')", name="ck_checks_source_type"),
    )

    # Random UUID4, so IDs cannot be guessed.
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(16))
    source_type: Mapped[str] = mapped_column(String(16))
    # SHA-256 hex of the deletion token. The token itself is never stored.
    deletion_token_hash: Mapped[str] = mapped_column(String(64))
    ruleset_version: Mapped[str | None] = mapped_column(String(32))
    masked_text: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(16))
    report: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Feedback(Base):
    """A student's view of whether a report was right. The comment is masked before saving."""

    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("verdict IN ('correct', 'wrong', 'unsure')", name="ck_feedback_verdict"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    check_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("checks.id", ondelete="CASCADE"), index=True
    )
    verdict: Mapped[str] = mapped_column(String(16))
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
