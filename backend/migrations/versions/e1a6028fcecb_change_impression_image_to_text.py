"""change impression image to text

Revision ID: e1a6028fcecb
Revises: 9d8d120b6259
"""

from alembic import op
import sqlalchemy as sa

revision = "e1a6028fcecb"
down_revision = "9d8d120b6259"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "impressions",
        "image",
        existing_type=sa.String(length=500),
        type_=sa.Text(),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "impressions",
        "image",
        existing_type=sa.Text(),
        type_=sa.String(length=500),
        existing_nullable=True,
    )