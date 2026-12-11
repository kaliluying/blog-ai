"""add post_likes table and pg_trgm search indexes

Revision ID: 9b2f1c4d7e83
Revises: 7f8cc9acd5b1
Create Date: 2026-12-11 16:20:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = '9b2f1c4d7e83'
down_revision: Union[str, Sequence[str], None] = '7f8cc9acd5b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'post_likes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('post_id', sa.Integer(), nullable=False),
        sa.Column('ip', sa.String(length=45), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('post_id', 'ip', name='post_likes_post_id_ip_key'),
    )
    op.create_index(op.f('ix_post_likes_id'), 'post_likes', ['id'], unique=False)
    op.create_index(op.f('ix_post_likes_post_id'), 'post_likes', ['post_id'], unique=False)

    # 三元组索引加速 ILIKE '%关键词%' 搜索
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_blog_posts_title_trgm "
        "ON blog_posts USING gin (title gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_blog_posts_excerpt_trgm "
        "ON blog_posts USING gin (excerpt gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_blog_posts_content_trgm "
        "ON blog_posts USING gin (content gin_trgm_ops)"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP INDEX IF EXISTS ix_blog_posts_content_trgm")
    op.execute("DROP INDEX IF EXISTS ix_blog_posts_excerpt_trgm")
    op.execute("DROP INDEX IF EXISTS ix_blog_posts_title_trgm")
    op.drop_index(op.f('ix_post_likes_post_id'), table_name='post_likes')
    op.drop_index(op.f('ix_post_likes_id'), table_name='post_likes')
    op.drop_table('post_likes')
