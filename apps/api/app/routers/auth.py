from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select, text

from app.core.audit import append_audit
from app.core.config import get_settings
from app.core.database import get_sessionmaker, set_tenant
from app.core.security import CurrentUser, SessionDep, create_token
from app.engines.notify import notify_expiring_skills
from app.models import Student, Tenant
from app.schemas.auth import DemoLoginRequest, DemoPersona, MeOut, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

DEMO_EMAILS = {
    DemoPersona.TPO_OFFICER: "tpo@vppcoe.example",
    DemoPersona.STUDENT: "rahul.sharma@vppcoe.example",
    DemoPersona.STUDENT_MINOR: "aarav.kulkarni@vppcoe.example",
    DemoPersona.RECRUITER: "recruiter@finstack.example",
    DemoPersona.FACULTY: "faculty@vppcoe.example",
    DemoPersona.TENANT_B_ADMIN: "admin@college-b.example",
}


@router.post("/demo-login")
async def demo_login(body: DemoLoginRequest) -> TokenResponse:
    settings = get_settings()
    if not settings.demo_mode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")

    async with get_sessionmaker().begin() as session:
        # The tenant is unknown until the user is found, so this one lookup goes through a
        # SECURITY DEFINER function instead of the RLS-protected table.
        row = (
            await session.execute(
                text("SELECT * FROM auth_lookup_user(:email)"),
                {"email": DEMO_EMAILS[body.persona]},
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "Demo data has not been seeded"
            )
        await set_tenant(session, row.tenant_id)
        await session.execute(text("SELECT refresh_minor_flags(:uid)"), {"uid": row.id})
        student = await session.scalar(select(Student).where(Student.user_id == row.id))
        if student:
            await notify_expiring_skills(session, student)
        await append_audit(
            session,
            tenant_id=row.tenant_id,
            action_type="DEMO_LOGIN",
            entity_type="user",
            entity_id=row.id,
            actor_user_id=row.id,
            actor_role=row.role,
        )

    minutes = settings.demo_token_minutes
    return TokenResponse(
        access_token=create_token(row.id, row.tenant_id, minutes),
        expires_in=minutes * 60,
        user=UserOut.model_validate(row),
    )


@router.get("/me")
async def me(user: CurrentUser, session: SessionDep) -> MeOut:
    tenant = await session.get(Tenant, user.tenant_id)
    return MeOut(
        **UserOut.model_validate(user).model_dump(),
        college=tenant.name,
        company_name=user.company_name,
        # Real accounts have a password and are not offered the demo role switcher.
        demo_mode=get_settings().demo_mode and user.password_hash is None,
    )
