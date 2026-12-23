from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routers import (
    accounts,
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
    accounts, auth, eligibility, exports, mock_drives, privacy, recruiters, students, tpo,
    verification,
):  # fmt: skip
    app.include_router(module.router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Say what is wrong without repeating the input, which may hold a password."""
    detail = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
