"""Store masked text and reports on checks; add feedback.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("checks", sa.Column("masked_text", sa.Text(), nullable=True))
    op.add_column("checks", sa.Column("language", sa.String(16), nullable=True))
    op.add_column("checks", sa.Column("report", postgresql.JSONB(), nullable=True))
    op.add_column("checks", sa.Column("error_code", sa.String(32), nullable=True))
    op.create_table(
        "feedback",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "check_id",
            sa.Uuid(),
            sa.ForeignKey("checks.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("verdict", sa.String(16), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("verdict IN ('correct', 'wrong', 'unsure')", name="ck_feedback_verdict"),
    )


def downgrade() -> None:
    op.drop_table("feedback")
    op.drop_column("checks", "error_code")
    op.drop_column("checks", "report")
    op.drop_column("checks", "language")
    op.drop_column("checks", "masked_text")
