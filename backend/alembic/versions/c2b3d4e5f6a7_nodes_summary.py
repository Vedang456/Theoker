"""Promote topics to knowledge nodes — add summary + updated_at

Revision ID: c2b3d4e5f6a7
Revises: b1a2c3d4e5f6
Create Date: 2026-06-22 01:00:00.000000

A Topic (kind='topic') is now a first-class Knowledge Node: it carries a synthesized
`summary` assimilated from its member sources. Additive — runs on boot.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c2b3d4e5f6a7"
down_revision: Union[str, None] = "b1a2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("topics", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("topics", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("topics", "updated_at")
    op.drop_column("topics", "summary")
