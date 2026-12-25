"""Persist household size and ingredient consumption for cooked meals."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261215_0005"
down_revision = "20261215_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("household_size", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_check_constraint(
        "ck_users_household_size", "users", "household_size BETWEEN 1 AND 100"
    )
    op.add_column(
        "menu_entries", sa.Column("consumed", postgresql.JSONB(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("menu_entries", "consumed")
    op.drop_constraint("ck_users_household_size", "users", type_="check")
    op.drop_column("users", "household_size")
