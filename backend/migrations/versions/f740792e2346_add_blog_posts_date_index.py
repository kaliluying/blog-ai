"""add blog_posts date index

Revision ID: f740792e2346
Revises: a49b87bd7452
Create Date: 2026-12-06 21:18:29.051395

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f740792e2346'
down_revision: Union[str, Sequence[str], None] = 'a49b87bd7452'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(op.f('ix_blog_posts_date'), 'blog_posts', ['date'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_blog_posts_date'), table_name='blog_posts')
