"""Run all of VeriPlace on one computer without Docker or an installed Node.js.

uv run --group local python -m app.scripts.run_local [--reset] [--no-browser]

PostgreSQL and Node.js come from ordinary Python packages. The database lives in `.local/`.
Untrusted code is refused: only Docker isolates it (see README, "What needs Docker").
"""

import argparse
import asyncio
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import webbrowser
from pathlib import Path

import asyncpg

ROOT = Path(__file__).resolve().parents[4]
API, WEB, LOCAL = ROOT / "apps/api", ROOT / "apps/web/prebuilt", ROOT / ".local"
DATA, SECRETS = LOCAL / "pgdata", LOCAL / "secrets.json"
EXE = ".exe" if os.name == "nt" else ""


def free_port(preferred: int) -> int:
    for port in (preferred, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise SystemExit("No free network port was found.")


def programs() -> tuple[Path, Path]:
    try:
        import nodejs_wheel
        import pixeltable_pgserver
    except ImportError as exc:
        raise SystemExit("Packages are missing. Start with run.bat, or see the README.") from exc
    # The package also holds PostgreSQL 18; the project targets 16.
    postgres = Path(pixeltable_pgserver.__file__).parent / "pginstall/bin"
    home = Path(nodejs_wheel.__file__).parent
    node = home / "node.exe" if os.name == "nt" else home / "bin/node"
    return postgres, node


def initialise(postgres: Path, keys: dict[str, str]) -> None:
    with tempfile.TemporaryDirectory() as folder:
        password = Path(folder) / "password"
        password.write_text(keys["admin"], encoding="ascii")
        subprocess.run(
            [
                postgres / f"initdb{EXE}", "-D", DATA, "-U", "postgres", "-E", "UTF8",
                "--locale=C", "--auth=scram-sha-256", f"--pwfile={password}",
            ],
            check=True, stdout=subprocess.DEVNULL,
        )  # fmt: skip


async def create_database(port: int, keys: dict[str, str]) -> None:
    conn = await asyncpg.connect(
        host="127.0.0.1", port=port, user="postgres", password=keys["admin"], database="postgres"
    )
    try:
        # Same restricted role as infra/postgres/init_rls.sql: it cannot bypass row security.
        if not await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = 'veriplace_app'"):
            await conn.execute(
                f"CREATE ROLE veriplace_app LOGIN PASSWORD '{keys['app']}' "
                "NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT"
            )
        if not await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = 'veriplace'"):
            await conn.execute("CREATE DATABASE veriplace")
        await conn.execute("GRANT CONNECT ON DATABASE veriplace TO veriplace_app")
    finally:
        await conn.close()


def wait_for(url: str, process: subprocess.Popen, name: str) -> None:
    for _ in range(120):
        if process.poll() is not None:
            raise SystemExit(f"{name} stopped while starting. See the messages above.")
        try:
            with urllib.request.urlopen(url, timeout=2):
                return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"{name} did not start within a minute.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="delete the demo data and reload it")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not (WEB / "server.js").exists():
        raise SystemExit(
            "apps/web/prebuilt is missing. Use the full zip, or run "
            "`npm ci && npm run build:prebuilt` in apps/web on a computer with Node.js."
        )
    postgres, node = programs()
    pg_ctl = postgres / f"pg_ctl{EXE}"
    if (DATA / "postmaster.pid").exists():
        # Left by a window that was closed, or another copy. Stopping it is always safe.
        subprocess.run(
            [pg_ctl, "-D", DATA, "-m", "fast", "-w", "stop"], capture_output=True, check=False
        )
    if args.reset:
        for path in (DATA, SECRETS):
            shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)

    LOCAL.mkdir(exist_ok=True)
    if not SECRETS.exists():
        if DATA.exists():
            raise SystemExit(".local/secrets.json is missing. Run again with --reset.")
        SECRETS.write_text(
            json.dumps({k: secrets.token_hex(32) for k in ("admin", "app", "jwt")}),
            encoding="ascii",
        )
    keys = json.loads(SECRETS.read_text(encoding="ascii"))
    if not (DATA / "PG_VERSION").exists():
        print("Creating the database (first run only)...", flush=True)
        initialise(postgres, keys)

    db, api, web = free_port(55432), free_port(8000), free_port(3000)
    # Unix sockets are off: the database is reachable only on this computer, with a password.
    options = f"-p {db} -c listen_addresses=127.0.0.1"
    if os.name != "nt":
        options += " -c unix_socket_directories=''"
    started = subprocess.run(
        [pg_ctl, "-D", DATA, "-l", LOCAL / "postgres.log", "-o", options, "-w", "start"],
        stdout=subprocess.DEVNULL, check=False,
    )  # fmt: skip
    if started.returncode:
        raise SystemExit(f"The database did not start. See {LOCAL / 'postgres.log'}")

    children: list[subprocess.Popen] = []
    try:
        asyncio.run(create_database(db, keys))
        host = f"127.0.0.1:{db}/veriplace"
        env = os.environ | {
            "DATABASE_URL": f"postgresql+asyncpg://veriplace_app:{keys['app']}@{host}",
            "DATABASE_ADMIN_URL": f"postgresql+asyncpg://postgres:{keys['admin']}@{host}",
            "JWT_SECRET": keys["jwt"], "DEMO_MODE": "true", "SANDBOX_MODE": "local_isolated",
        }  # fmt: skip
        print("Preparing the demo data...", flush=True)
        for step in (["alembic", "upgrade", "head"], ["app.scripts.seed_demo"]):
            subprocess.run([sys.executable, "-m", *step], cwd=API, env=env, check=True)
        server = [sys.executable, "-m", "uvicorn", "app.main:app", "--log-level", "warning"]
        children.append(subprocess.Popen([*server, "--port", str(api)], cwd=API, env=env))
        wait_for(f"http://127.0.0.1:{api}/health", children[-1], "The API")
        web_env = os.environ | {
            "API_URL": f"http://127.0.0.1:{api}/api/v1", "PORT": str(web),
            "HOSTNAME": "127.0.0.1", "NODE_ENV": "production",
        }  # fmt: skip
        children.append(subprocess.Popen([node, "server.js"], cwd=WEB, env=web_env))
        link = f"http://localhost:{web}"
        wait_for(f"http://127.0.0.1:{web}", children[-1], "The website")
        print(f"\n  VeriPlace is running:  {link}\n  Press Ctrl+C here to stop it.\n", flush=True)
        if not args.no_browser:
            webbrowser.open(link)
        while all(c.poll() is None for c in children):
            time.sleep(1)
        raise SystemExit("Part of VeriPlace stopped. See the messages above.")
    except KeyboardInterrupt:
        print("Stopping...")
    finally:
        for child in children:
            child.terminate()
        for child in children:
            child.wait(timeout=10)
        subprocess.run([pg_ctl, "-D", DATA, "-m", "fast", "-w", "stop"], capture_output=True)


if __name__ == "__main__":
    main()
