from fastapi import FastAPI

from app.routers import (
    auth,
    eligibility,
    exports,
    mock_drives,
    privacy,
    recruiters,
    students,
    tpo,
    verification,
)

app = FastAPI(title="VeriPlace API", version="1.0.0")
for module in (
    auth, eligibility, exports, mock_drives, privacy, recruiters, students, tpo, verification,
):  # fmt: skip
    app.include_router(module.router, prefix="/api/v1")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
