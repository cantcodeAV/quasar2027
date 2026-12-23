"""Real accounts: ask for one, get it approved by the college's placement office, sign in."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit
from app.core.config import get_settings
from app.core.database import get_sessionmaker, set_tenant
from app.core.passwords import (
    clear_failures,
    hash_password,
    password_matches,
    record_failure,
    too_many_failures,
)
from app.core.security import SessionDep, create_token
from app.engines.notify import notify, notify_expiring_skills
from app.models import AccountRequest, Student, Tenant, User
from app.routers.deps import Officer
from app.schemas.accounts import (
    AccountDecision,
    AccountRequestOut,
    CollegeOut,
    LoginIn,
    RegisterIn,
)
from app.schemas.api import Message
from app.schemas.auth import TokenResponse, UserOut

router = APIRouter(tags=["accounts"])

MAX_WAITING = 500  # per college, so that a script cannot fill the queue without end
TAKEN = "This email already has an account or a request waiting. Log in instead"


@router.get("/auth/colleges")
async def colleges() -> list[CollegeOut]:
    async with get_sessionmaker().begin() as session:
        rows = await session.execute(text("SELECT * FROM auth_list_colleges()"))
        return [CollegeOut.model_validate(r) for r in rows]


async def _roll_number_taken(session: AsyncSession, roll_number: str) -> bool:
    query = select(Student.id).where(func.lower(Student.roll_number) == roll_number.lower())
    return await session.scalar(query.limit(1)) is not None


@router.post("/auth/register", status_code=201)
async def register(body: RegisterIn) -> Message:
    """Save a request. It gives no access until an officer of that college approves it."""
    password_hash = await hash_password(body.password.get_secret_value())
    try:
        async with get_sessionmaker().begin() as session:
            lookup = {"email": body.email}
            user = await session.execute(text("SELECT id FROM auth_lookup_user(:email)"), lookup)
            earlier = (
                await session.execute(text("SELECT * FROM auth_lookup_request(:email)"), lookup)
            ).one_or_none()
            if user.first() or (earlier and earlier.status == "PENDING"):
                raise HTTPException(409, TAKEN)
            await set_tenant(session, body.college_id)
            college = await session.get(Tenant, body.college_id)
            if college is None or college.tenant_type != "COLLEGE":
                raise HTTPException(422, "Choose a college from the list")
            waiting = select(func.count()).where(AccountRequest.status == "PENDING")
            if await session.scalar(waiting) >= MAX_WAITING:
                raise HTTPException(429, "Too many requests are waiting. Try again later")
            request = AccountRequest(
                tenant_id=college.id, email=body.email, full_name=body.full_name,
                role=body.proof.role, password_hash=password_hash,
                proof_json=body.proof.model_dump(mode="json", exclude={"role"}),
            )  # fmt: skip
            session.add(request)
            await session.flush()
            officers = await session.scalars(
                select(User.id).where(User.role.in_(("TPO_OFFICER", "COLLEGE_ADMIN")))
            )
            await notify(
                session, college.id, list(officers), f"account:{request.id}",
                "New account request", f"{body.full_name} is waiting for your check.",
                "/tpo/approvals?tab=accounts",
            )  # fmt: skip
            await append_audit(
                session, tenant_id=college.id, action_type="ACCOUNT_REQUESTED",
                entity_type="account_request", entity_id=request.id,
                payload={"role": request.role},
            )  # fmt: skip
    except IntegrityError as exc:  # the same email was sent twice at the same moment
        raise HTTPException(409, TAKEN) from exc
    return Message(message=f"Your request was sent to the placement office of {college.name}")


@router.post("/auth/login")
async def login(body: LoginIn) -> TokenResponse:
    if too_many_failures(body.email):
        raise HTTPException(429, "Too many wrong passwords. Wait 15 minutes and try again")
    async with get_sessionmaker().begin() as session:
        lookup = {"email": body.email}
        found = (
            await session.execute(text("SELECT * FROM auth_lookup_user(:email)"), lookup)
        ).one_or_none()
        asked = None
        if found is None:
            asked = (
                await session.execute(text("SELECT * FROM auth_lookup_request(:email)"), lookup)
            ).one_or_none()
        user = request = None
        if found:
            await set_tenant(session, found.tenant_id)
            user = await session.get(User, found.id)
        elif asked:
            await set_tenant(session, asked.tenant_id)
            request = await session.get(AccountRequest, asked.id)
        # Demo users have no password, so nobody can log in as one of them here.
        holder = user or request
        password = body.password.get_secret_value()
        if not await password_matches(password, holder.password_hash if holder else None):
            record_failure(body.email)
            raise HTTPException(401, "The email or password is not right")
        clear_failures(body.email)
        if user is None:
            if request.status == "PENDING":
                raise HTTPException(
                    403, "Your account is waiting for approval by your college's placement office"
                )
            raise HTTPException(403, f"Your request was not approved: {request.reviewer_note}")

        await session.execute(text("SELECT refresh_minor_flags(:uid)"), {"uid": user.id})
        student = await session.scalar(select(Student).where(Student.user_id == user.id))
        if student:
            await notify_expiring_skills(session, student)
        await append_audit(
            session, tenant_id=user.tenant_id, action_type="LOGIN", entity_type="user",
            entity_id=user.id, actor_user_id=user.id, actor_role=user.role,
        )  # fmt: skip
        out = UserOut.model_validate(user)
    minutes = get_settings().session_minutes
    return TokenResponse(
        access_token=create_token(out.id, out.tenant_id, minutes),
        expires_in=minutes * 60,
        user=out,
    )


@router.get("/tpo/account-requests")
async def account_requests(
    _: Officer, session: SessionDep, status: Literal["PENDING", "DECIDED"] = "PENDING"
) -> list[AccountRequestOut]:
    pending = AccountRequest.status == "PENDING"
    order = AccountRequest.created_at if status == "PENDING" else AccountRequest.decided_at.desc()
    return list(
        await session.scalars(
            select(AccountRequest)
            .where(pending if status == "PENDING" else ~pending)
            .order_by(order)
            .limit(100)
        )
    )


@router.post("/tpo/account-requests/{request_id}/decide")
async def decide_account(
    request_id: UUID, body: AccountDecision, officer: Officer, session: SessionDep
) -> Message:
    request = await session.get(AccountRequest, request_id, with_for_update=True)
    if request is None:
        raise HTTPException(404, "Request not found")
    if request.status != "PENDING":
        raise HTTPException(409, "This request has already been decided")
    proof = request.proof_json
    if body.decision == "APPROVED":
        if request.role == "STUDENT" and await _roll_number_taken(session, proof["roll_number"]):
            raise HTTPException(409, "Another student already has this roll number")
        user = User(
            tenant_id=request.tenant_id, email=request.email, full_name=request.full_name,
            role=request.role, password_hash=request.password_hash,
            company_name=proof.get("company_name"),
        )  # fmt: skip
        session.add(user)
        try:
            await session.flush()
            if request.role == "STUDENT":
                # No consents are created: the student chooses them after signing in.
                session.add(
                    Student(
                        tenant_id=request.tenant_id, user_id=user.id,
                        roll_number=proof["roll_number"], branch=proof["branch"],
                        graduation_year=proof["graduation_year"],
                        cgpa=Decimal(str(proof["cgpa"])),
                        active_backlogs=proof["active_backlogs"], gender=proof["gender"],
                        category=proof["category"],
                        date_of_birth=date.fromisoformat(proof["date_of_birth"]),
                    )
                )  # fmt: skip
                await session.flush()
        except IntegrityError as exc:
            raise HTTPException(409, "This email or roll number is already in use") from exc
        request.password_hash = None  # it now belongs to the user row
    else:
        request.proof_json = {}  # personal details are not kept for someone who was refused
    request.status = body.decision
    request.reviewer_user_id, request.reviewer_note = officer.id, body.note
    request.decided_at = datetime.now(UTC)
    await append_audit(
        session, tenant_id=officer.tenant_id, action_type=f"ACCOUNT_{body.decision}",
        entity_type="account_request", entity_id=request.id, actor_user_id=officer.id,
        actor_role=officer.role, payload={"role": request.role, "note": body.note},
    )  # fmt: skip
    return Message(message=f"{request.full_name}'s account was {body.decision.lower()}")
