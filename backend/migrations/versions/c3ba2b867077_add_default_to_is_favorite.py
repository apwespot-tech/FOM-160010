"""add default to is_favorite

Revision ID: c3ba2b867077
Revises: 28943073ff6b
Create Date: 2026-12-23 16:08:48.553451

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3ba2b867077'
down_revision: Union[str, Sequence[str], None] = '28943073ff6b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "UPDATE impressions SET is_favorite = false "
        "WHERE is_favorite IS NULL"
    )

    op.alter_column(
        "impressions",
        "is_favorite",
        existing_type=sa.Boolean(),
        nullable=False,
        server_default=sa.text("false"),
    )


def downgrade() -> None:
    op.alter_column(
        "impressions",
        "is_favorite",
        existing_type=sa.Boolean(),
        nullable=True,
        server_default=None,
    )
