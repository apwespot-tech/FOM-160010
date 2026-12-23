from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool


@pytest.mark.integration
def test_upgrade_preserves_existing_purchases_and_allows_new_batches(
    postgres_url: str,
) -> None:
    config = Config(
        str(Path(__file__).resolve().parents[2] / "backend" / "alembic.ini")
    )
    engine = create_engine(postgres_url, poolclass=NullPool, hide_parameters=True)
    # Roll back the isolated schema together with its fixtures on close.
    with engine.connect() as db:
        db.exec_driver_sql("CREATE SCHEMA migration_test")
        db.exec_driver_sql("SET LOCAL search_path TO migration_test")
        config.attributes["connection"] = db
        command.upgrade(config, "20261215_0001")
        db.exec_driver_sql(
            "INSERT INTO users (email, password_hash) VALUES ('migration@example.com', 'unused')"
        )
        db.exec_driver_sql("""
            INSERT INTO ingredients (owner_id, name, name_key, unit, price, price_quantity)
            VALUES (1, 'Рис', 'рис', 'g', 50, 500)
        """)
        db.exec_driver_sql("""
            INSERT INTO menu_weeks (owner_id, week_start)
            VALUES (1, date_trunc('week', current_date)::date)
        """)
        db.exec_driver_sql("""
            INSERT INTO shopping_purchases (owner_id, week_start, ingredient_id, quantity)
            SELECT owner_id, week_start, 1, 200 FROM menu_weeks
        """)
        command.upgrade(config, "head")
        assert (
            db.exec_driver_sql("SELECT quantity FROM pantry_stock").scalar_one() == 500
        )
        db.exec_driver_sql("UPDATE ingredients SET price = 40, price_quantity = 300")
        db.exec_driver_sql("""
            INSERT INTO shopping_purchases
                (owner_id, week_start, ingredient_id, quantity, stocked_quantity, package_price, package_size)
            SELECT owner_id, week_start, 1, 300, 300, 40, 300 FROM menu_weeks
        """)
        rows = db.exec_driver_sql("""
            SELECT quantity, package_price, package_size FROM shopping_purchases ORDER BY id
        """)
        assert [tuple(row) for row in rows] == [(500, 50, 500), (300, 40, 300)]
        command.downgrade(config, "20261215_0005")
        assert (
            db.exec_driver_sql("SELECT quantity FROM shopping_purchases").scalar_one()
            == 800
        )
