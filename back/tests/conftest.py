import os
from urllib.parse import urlparse

# Resolve the dedicated test database BEFORE importing application modules that
# create the SQLAlchemy engine. Connection strings live in back/.env or in
# environment variables; tests intentionally contain no real credentials.
from app.core.config import Settings

_settings = Settings()
_test_url = os.environ.get("TEST_DATABASE_URL") or _settings.test_database_url
if not _test_url:
    raise RuntimeError(
        "Укажите TEST_DATABASE_URL в back/.env или переменной окружения "
        "перед запуском тестов."
    )
_test_db_name = urlparse(_test_url.replace("+asyncpg", "")).path.lstrip("/")
if not _test_db_name.endswith("_test"):
    raise RuntimeError(
        "TEST_DATABASE_URL должен указывать на отдельную базу с суффиксом _test "
        f"(сейчас: {_test_db_name or 'не указана'})."
    )
os.environ["DATABASE_URL"] = _test_url

import httpx  # noqa: E402
import pytest_asyncio  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app import models as _models  # noqa: E402, F401
from app.main import app as fastapi_app  # noqa: E402


@pytest_asyncio.fixture
async def reset_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Each test runs in its own event loop; never reuse asyncpg connections
    # that belong to an already closed loop.
    await engine.dispose()


@pytest_asyncio.fixture
async def client(reset_database):
    transport = httpx.ASGITransport(app=fastapi_app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as async_client:
        yield async_client
