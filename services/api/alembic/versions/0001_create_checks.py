"""Create the checks table.

Revision ID: 0001
Revises:
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("hiresafe",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "checks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("source_type", sa.String(16), nullable=False),
        sa.Column("deletion_token_hash", sa.String(64), nullable=False),
        sa.Column("ruleset_version", sa.String(32), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'partial', 'complete', 'failed')",
            name="ck_checks_status",
        ),
        sa.CheckConstraint("source_type IN ('text', 'upload')", name="ck_checks_source_type"),
    )
    op.create_index("ix_checks_expires_at", "checks", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_checks_expires_at", table_name="checks")
    op.drop_table("checks")
