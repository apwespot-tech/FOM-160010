import os
from logging.config import fileConfig

from alembic import context
from mealbasket_api.models import Base
from sqlalchemy import Connection, create_engine, pool

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def database_url() -> str:
    url = config.get_main_option("sqlalchemy.url") or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL must contain the PostgreSQL DSN")
    return url


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        url=database_url(),
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
elif connection := config.attributes.get("connection"):
    migrate(connection)
else:
    engine = create_engine(
        database_url(), poolclass=pool.NullPool, hide_parameters=True
    )
    with engine.connect() as migration_connection:
        migrate(migration_connection)
    engine.dispose()
