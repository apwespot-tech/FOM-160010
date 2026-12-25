"""Track shopping quantities transferred to pantry stock."""

import sqlalchemy as sa
from alembic import op

revision = "20261215_0002"
down_revision = "20261215_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "shopping_purchases",
        sa.Column(
            "stocked_quantity",
            sa.Numeric(22, 3),
            nullable=False,
            server_default="0",
        ),
    )
    op.execute(
        """
        UPDATE recipes
        SET instructions = array_replace(
            instructions,
            'Залейте филе литром воды, доведите до кипения и снимите пену.',
            'Залейте филе водой до желаемой густоты, доведите до кипения и снимите пену.'
        )
        WHERE title = 'Куриный суп с рисом'
        """
    )
    op.execute(
        """
        UPDATE recipes
        SET instructions = array_replace(
            instructions,
            'Влейте около 400 мл воды и тушите около 20 минут, пока чечевица не станет мягкой.',
            'Влейте воду до желаемой густоты и тушите около 20 минут, пока чечевица не станет мягкой.'
        )
        WHERE title = 'Тушёная чечевица с овощами'
        """
    )


def downgrade() -> None:
    op.drop_column("shopping_purchases", "stocked_quantity")
