"""Daily LLM spend ledger for the spending cap.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "llm_spend",
        # UTC day.
        sa.Column("day", sa.Date(), primary_key=True),
        # Whole micro-dollars (1 USD = 1,000,000). Reserved = calls in flight; spent = settled.
        sa.Column("reserved_micro", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("spent_micro", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("calls", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("reserved_micro >= 0", name="ck_llm_spend_reserved"),
        sa.CheckConstraint("spent_micro >= 0", name="ck_llm_spend_spent"),
    )


def downgrade() -> None:
    op.drop_table("llm_spend")
