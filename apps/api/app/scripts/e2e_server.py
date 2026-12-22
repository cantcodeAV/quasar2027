"""Serve the API on a throwaway `veriplace_e2e` database. The demo database is never touched.

uv run python -m app.scripts.e2e_server [port]
"""

import asyncio
import os
import subprocess
import sys

from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings

DB = "veriplace_e2e"


async def recreate(admin_url: str) -> None:
    engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with engine.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)"))
        await conn.execute(text(f"CREATE DATABASE {DB}"))
    await engine.dispose()


def main() -> None:
    settings = get_settings()
    asyncio.run(recreate(settings.database_admin_url))
    env = os.environ | {"DEMO_MODE": "true", "MOCK_LLM": "true"}
    for name, url in (
        ("DATABASE_URL", settings.database_url),
        ("DATABASE_ADMIN_URL", settings.database_admin_url),
    ):
        env[name] = make_url(url).set(database=DB).render_as_string(hide_password=False)
    for args in (["alembic", "upgrade", "head"], ["app.scripts.seed_demo"]):
        subprocess.run([sys.executable, "-m", *args], check=True, env=env)
    port = sys.argv[1] if len(sys.argv) > 1 else "8100"
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", port, "--log-level", "warning"],
        env=env,
    )
    try:
        sys.exit(server.wait())
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
