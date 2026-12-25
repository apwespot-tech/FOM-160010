"""Store manual shopping items under their owner's week."""

import sqlalchemy as sa
from alembic import op

revision = "20261223_0007"
down_revision = "20261223_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "custom_shopping_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner_id", sa.Integer, nullable=False),
        sa.Column("week_start", sa.Date, nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("checked", sa.Boolean, nullable=False, server_default="false"),
        sa.ForeignKeyConstraint(
            ["owner_id", "week_start"],
            ["menu_weeks.owner_id", "menu_weeks.week_start"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "length(btrim(name)) > 0", name="ck_custom_shopping_items_name"
        ),
    )
    op.create_index(
        "ix_custom_shopping_items_week",
        "custom_shopping_items",
        ["owner_id", "week_start"],
    )


def downgrade() -> None:
    op.drop_table("custom_shopping_items")
