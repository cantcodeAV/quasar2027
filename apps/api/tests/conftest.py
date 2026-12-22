"""Tests run on real PostgreSQL, never on the demo database.

A template is migrated and seeded once per run; each test file then gets its own fresh copy, so
files cannot affect each other and may run in parallel processes.
"""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings
from app.core.database import get_engine

TEST_DB = f"veriplace_test_{os.getpid()}"
TEMPLATE = f"{TEST_DB}_template"
API_DIR = Path(__file__).resolve().parents[1]

_dev = Settings(demo_mode=True)
_admin_url = make_url(_dev.database_admin_url)


def _test_url(url: str) -> str:
    return make_url(url).set(database=TEST_DB).render_as_string(hide_password=False)


os.environ["DATABASE_URL"] = _test_url(_dev.database_url)
os.environ["DATABASE_ADMIN_URL"] = _test_url(_dev.database_admin_url)
os.environ["DEMO_MODE"] = "true"
get_settings.cache_clear()


async def _admin_sql(*statements: str) -> None:
    engine = create_async_engine(_admin_url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    async with engine.connect() as conn:
        for statement in statements:
            await conn.execute(text(statement))
    await engine.dispose()


@pytest.fixture(scope="session")
def template():
    asyncio.run(_admin_sql(f"CREATE DATABASE {TEMPLATE}"))
    url = make_url(_dev.database_admin_url).set(database=TEMPLATE)
    env = os.environ | {"DATABASE_ADMIN_URL": url.render_as_string(hide_password=False)}
    try:
        for args in (["alembic", "upgrade", "head"], ["app.scripts.seed_demo"]):
            subprocess.run([sys.executable, "-m", *args], cwd=API_DIR, check=True, env=env)
        yield
    finally:
        asyncio.run(_admin_sql(f"DROP DATABASE {TEMPLATE} WITH (FORCE)"))


@pytest.fixture(scope="module", autouse=True)
async def database(template):
    await _admin_sql(f"CREATE DATABASE {TEST_DB} TEMPLATE {TEMPLATE}")
    yield
    await get_engine().dispose()
    await _admin_sql(f"DROP DATABASE {TEST_DB} WITH (FORCE)")


@pytest.fixture(scope="module")
async def admin_engine(database):
    engine = create_async_engine(get_settings().database_admin_url, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture
async def admin(admin_engine):
    """Superuser session that bypasses RLS and is always rolled back."""
    async with AsyncSession(admin_engine, expire_on_commit=False) as session:
        yield session
        await session.rollback()


@pytest.fixture
async def login(database):
    """`await login("tpo@vppcoe.example")` gives an HTTP client signed in as that user."""
    from app.core.security import create_token
    from app.main import app
    from app.scripts.seed_demo import uid

    clients = []

    async def _login(email: str, tenant: str = "A") -> AsyncClient:
        client = AsyncClient(
            transport=ASGITransport(app),
            base_url="http://test/api/v1",
            headers={"Authorization": f"Bearer {create_token(uid(email), uid(tenant), 30)}"},
        )
        clients.append(client)
        return client

    yield _login
    for client in clients:
        await client.aclose()
