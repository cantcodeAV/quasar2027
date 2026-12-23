"""Creating an account. Each role proves itself with different details."""

from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.api import Note, Row, ShortText

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254,
        pattern=r"^[^@\s]+@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+$",
    ),
]  # fmt: skip
Reference = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=60, pattern=r"^[\w ./-]+$"),
]
Link = Annotated[HttpUrl, Field(max_length=500)]
Branch = Literal["CSE", "IT", "EXTC", "MECH", "POLYTECHNIC"]
AccountRole = Literal["STUDENT", "FACULTY", "TPO_OFFICER", "COLLEGE_ADMIN", "RECRUITER"]

# Anyone can open one of these, so they show nothing about where a person works.
PERSONAL_MAIL = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.in", "yahoo.in", "ymail.com",
    "outlook.com", "hotmail.com", "live.com", "msn.com", "icloud.com", "me.com", "aol.com",
    "proton.me", "protonmail.com", "rediffmail.com", "zoho.com", "zohomail.in", "gmx.com",
    "mail.com", "yandex.com",
}  # fmt: skip


class Proof(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StudentProof(Proof):
    role: Literal["STUDENT"]
    roll_number: Reference
    branch: Branch
    graduation_year: int
    date_of_birth: date
    cgpa: float = Field(ge=0, le=10)
    active_backlogs: int = Field(ge=0, le=60)
    gender: Literal["MALE", "FEMALE", "OTHER"]
    category: Literal["OPEN", "OBC", "SC", "ST", "EWS"]

    @field_validator("graduation_year")
    @classmethod
    def _current_batch(cls, value: int) -> int:
        year = datetime.now(UTC).year
        if not year - 1 <= value <= year + 6:
            raise ValueError(f"must be between {year - 1} and {year + 6}")
        return value

    @field_validator("date_of_birth")
    @classmethod
    def _plausible_age(cls, value: date) -> date:
        if not 14 <= datetime.now(UTC).year - value.year <= 80:
            raise ValueError("check the year")
        return value


class FacultyProof(Proof):
    role: Literal["FACULTY"]
    employee_id: Reference
    department: Branch
    designation: ShortText
    college_page: Link


class OfficerProof(Proof):
    role: Literal["TPO_OFFICER"]
    employee_id: Reference
    designation: ShortText
    appointment_letter: Reference
    office_phone: Annotated[
        str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9][0-9 -]{6,16}[0-9]$")
    ]
    college_page: Link


class AdminProof(Proof):
    role: Literal["COLLEGE_ADMIN"]
    employee_id: Reference
    designation: ShortText
    aishe_code: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]-?[0-9]{3,6}$"),
    ]
    authorisation_letter: Reference


class RecruiterProof(Proof):
    role: Literal["RECRUITER"]
    company_name: ShortText
    designation: ShortText
    company_website: Link
    profile_link: Link


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    college_id: UUID
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
    ]
    email: Email
    password: SecretStr = Field(min_length=10, max_length=128)
    proof: Annotated[
        StudentProof | FacultyProof | OfficerProof | AdminProof | RecruiterProof,
        Field(discriminator="role"),
    ]

    @model_validator(mode="after")
    def _work_email(self) -> "RegisterIn":
        domain = self.email.rsplit("@", 1)[1]
        if self.proof.role != "STUDENT" and domain in PERSONAL_MAIL:
            place = "company" if self.proof.role == "RECRUITER" else "college"
            raise ValueError(f"Use your {place} email address, not a personal one")
        if isinstance(self.proof, RecruiterProof):
            site = (self.proof.company_website.host or "").lower().removeprefix("www.")
            if domain != site and not domain.endswith(f".{site}"):
                raise ValueError("Your email address must be at your company website's domain")
        return self


class LoginIn(BaseModel):
    email: Email
    password: SecretStr = Field(min_length=1, max_length=128)


class CollegeOut(Row):
    id: UUID
    name: str


class AccountRequestOut(Row):
    """What an officer sees. It never includes the password hash."""

    id: UUID
    email: str
    full_name: str
    role: AccountRole
    proof_json: dict[str, Any]
    status: Literal["PENDING", "APPROVED", "REJECTED"]
    reviewer_note: str | None
    created_at: datetime
    decided_at: datetime | None


class AccountDecision(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    note: Note
