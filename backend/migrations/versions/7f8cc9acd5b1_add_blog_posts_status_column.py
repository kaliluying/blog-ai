"""add blog_posts status column

Revision ID: 7f8cc9acd5b1
Revises: f740792e2346
Create Date: 2026-12-06 21:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7f8cc9acd5b1'
down_revision: Union[str, Sequence[str], None] = 'f740792e2346'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'blog_posts',
        sa.Column('status', sa.String(length=20), server_default='published', nullable=False),
    )
    op.create_index(op.f('ix_blog_posts_status'), 'blog_posts', ['status'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_blog_posts_status'), table_name='blog_posts')
    op.drop_column('blog_posts', 'status')
