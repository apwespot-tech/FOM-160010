from collections.abc import Iterator
from os import getenv
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    if url := getenv("TEST_DATABASE_URL"):
        yield url
        return

    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer("postgres:17-alpine", driver="psycopg") as postgres:
        yield postgres.get_connection_url()


@pytest.fixture(scope="session")
def database_url(postgres_url: str) -> str:
    from alembic import command
    from alembic.config import Config

    project_dir = Path(__file__).resolve().parents[1]
    config = Config(str(project_dir / "backend" / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", postgres_url.replace("%", "%%"))
    command.upgrade(config, "head")
    return postgres_url


@pytest.fixture
def client(database_url: str) -> Iterator[TestClient]:
    from fastapi.testclient import TestClient
    from mealbasket_api.app import create_app

    with TestClient(create_app(database_url=database_url)) as test_client:
        yield test_client
