"""V2 knowledge modeling — topics & knowledge_topics

Revision ID: b1a2c3d4e5f6
Revises: 6dedda0226c7
Create Date: 2026-06-22 00:00:00.000000

Adds the topic graph substrate (topics + object↔topic association). Additive —
existing data is preserved; runs automatically via `alembic upgrade head` on boot.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b1a2c3d4e5f6"
down_revision: Union[str, None] = "6dedda0226c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "topics",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "name", "kind", name="uq_topic_user_name_kind"),
    )
    op.create_index(op.f("ix_topics_user_id"), "topics", ["user_id"])
    op.create_table(
        "knowledge_topics",
        sa.Column("knowledge_object_id", sa.UUID(), nullable=False),
        sa.Column("topic_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["knowledge_object_id"], ["knowledge_objects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("knowledge_object_id", "topic_id"),
    )


def downgrade() -> None:
    op.drop_table("knowledge_topics")
    op.drop_index(op.f("ix_topics_user_id"), table_name="topics")
    op.drop_table("topics")
