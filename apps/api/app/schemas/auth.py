from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DemoPersona(StrEnum):
    TPO_OFFICER = "TPO_OFFICER"
    STUDENT = "STUDENT"
    STUDENT_MINOR = "STUDENT_MINOR"
    RECRUITER = "RECRUITER"
    FACULTY = "FACULTY"
    TENANT_B_ADMIN = "TENANT_B_ADMIN"


class DemoLoginRequest(BaseModel):
    persona: DemoPersona


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    full_name: str
    role: str


class MeOut(UserOut):
    college: str
    company_name: str | None
    demo_mode: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
