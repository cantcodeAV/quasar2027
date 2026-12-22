# Instructions for coding agents (Antigravity and others)

VeriPlace is already built. To run it, do NOT install Docker, Node.js or PostgreSQL.

- Windows: run `.\run.bat` in the project root and leave that terminal open.
- macOS or Linux: `cd apps/api && uv run --python 3.12 --no-default-groups --group local python -m app.scripts.run_local`
- Open the link it prints, normally http://localhost:3000. Reload demo data with `run.bat --reset`.

`docker-compose.yml`, `start.ps1`, `Makefile` and `.devcontainer` are only for the optional Docker setup.

Rules: do not weaken sign-in, consent, tenant isolation, the audit trail or the sandbox to make something work.
`SANDBOX_MODE=local_isolated` refuses unknown code on purpose. Never print or commit secrets.
After changing `apps/web`, run `npm run build:prebuilt` there (needs Node.js), because `run.bat` serves `apps/web/prebuilt`.
