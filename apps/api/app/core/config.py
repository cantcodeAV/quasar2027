from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-hackathon-secret-change-in-prod"
REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://veriplace_app:veriplace_pass@localhost:5432/veriplace"
    # Migrations and seeding only. Request handlers must never use this.
    database_admin_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/veriplace"
    jwt_secret: str = DEV_JWT_SECRET
    demo_mode: bool = False
    demo_token_minutes: int = 60
    session_minutes: int = 480  # for people who log in with a password
    # "docker" isolates untrusted code. "local_isolated" is not real isolation, so it only runs
    # the built-in reference answers and refuses everything else.
    sandbox_mode: Literal["docker", "local_isolated"] = "docker"
    sandbox_python_image: str = "python:3.12-alpine"
    sandbox_node_image: str = "node:22-alpine"
    mock_llm: bool = True
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    # Base64 of a 32-byte Ed25519 seed. When empty, a key is derived from JWT_SECRET.
    vc_signing_key: str = ""

    @model_validator(mode="after")
    def _no_dev_secret_outside_demo(self) -> "Settings":
        if not self.demo_mode and self.jwt_secret == DEV_JWT_SECRET:
            raise ValueError("Set a private JWT_SECRET when DEMO_MODE is not true")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
