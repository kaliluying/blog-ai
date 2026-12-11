"""add search_logs

Revision ID: e04404c059c5
Revises: 9b2f1c4d7e83
Create Date: 2026-12-11 16:35:35.242586

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e04404c059c5"
down_revision: Union[str, Sequence[str], None] = "9b2f1c4d7e83"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "search_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("query", sa.String(length=200), nullable=False),
        sa.Column("result_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_search_logs_id"), "search_logs", ["id"], unique=False)
    op.create_index(
        op.f("ix_search_logs_created_at"), "search_logs", ["created_at"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_search_logs_created_at"), table_name="search_logs")
    op.drop_index(op.f("ix_search_logs_id"), table_name="search_logs")
    op.drop_table("search_logs")
