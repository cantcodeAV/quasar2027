from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException
from sqlalchemy import select, update

from app.core.audit import append_audit
from app.core.security import SessionDep
from app.models import ConsentRecord, Drive, Shortlist
from app.routers.deps import Me, StudentUser
from app.schemas.api import PrivacyOut, ToggleIn

router = APIRouter(prefix="/privacy", tags=["privacy"])
SCOPES = {
    "GITHUB_READONLY": ("GitHub evidence", "Lets your GitHub username support your skill proof."),
    "RECRUITER_DISCOVERY": (
        "Recruiter discovery",
        "Recruiters can find your verified skills. Your name appears only if they shortlist you.",
    ),
    "MOCK_ANALYTICS": (
        "Typing signals in the sandbox",
        "Counts typed and pasted characters for mentor review. It never changes your result.",
    ),
}
Scope = Literal["GITHUB_READONLY", "RECRUITER_DISCOVERY", "MOCK_ANALYTICS"]


def _locked(student, scope: str) -> str | None:
    if scope == "MOCK_ANALYTICS" and student.behavioral_tracking_blocked:
        return "Never collected from students under 18"
    if student.is_minor and not student.parental_consent_verified:
        return "Needs a parent or guardian's consent first"
    return None


@router.get("/consents")
async def consents(me: Me, session: SessionDep) -> PrivacyOut:
    latest: dict[str, ConsentRecord] = {}
    for record in await session.scalars(
        select(ConsentRecord)
        .where(ConsentRecord.student_id == me.id)
        .order_by(ConsentRecord.granted_at)
    ):
        latest[record.scope] = record
    items = []
    for scope, (label, purpose) in SCOPES.items():
        r = latest.get(scope)
        items.append(
            {
                "scope": scope,
                "label": label,
                "purpose": purpose,
                "granted": bool(r and r.granted and r.revoked_at is None),
                "changed_at": (r.revoked_at or r.granted_at) if r else None,
                "locked_reason": _locked(me, scope),
            }
        )
    shared = await session.execute(
        select(Drive.company_name, Shortlist.created_at)
        .join(Drive, Drive.id == Shortlist.drive_id)
        .where(Shortlist.student_id == me.id)
        .order_by(Shortlist.created_at.desc())
        .limit(50)
    )
    return PrivacyOut(
        is_minor=me.is_minor,
        parental_consent_verified=me.parental_consent_verified,
        behavioral_tracking_blocked=me.behavioral_tracking_blocked,
        consents=items,
        sharing_log=[
            {"shared_with": c, "what": "Name, college email, verified skills", "at": at}
            for c, at in shared
        ],
    )


@router.post("/consents/{scope}/toggle")
async def toggle(
    scope: Scope, body: ToggleIn, me: Me, user: StudentUser, session: SessionDep
) -> PrivacyOut:
    reason = _locked(me, scope)
    if body.granted and reason:
        raise HTTPException(403, reason)
    now = datetime.now(UTC)
    revoked = await session.execute(
        update(ConsentRecord)
        .where(
            ConsentRecord.student_id == me.id,
            ConsentRecord.scope == scope,
            ConsentRecord.granted,
            ConsentRecord.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    if body.granted:
        session.add(
            ConsentRecord(
                tenant_id=me.tenant_id, student_id=me.id, scope=scope, granted=True,
                granted_at=now, retention_until=now + timedelta(days=365),
            )
        )  # fmt: skip
    if scope == "GITHUB_READONLY":
        me.github_oauth_active = body.granted
    if body.granted or revoked.rowcount:
        await append_audit(
            session, tenant_id=me.tenant_id, entity_type="consent", entity_id=scope,
            action_type="CONSENT_GRANTED" if body.granted else "CONSENT_REVOKED",
            actor_user_id=user.id, actor_role=user.role,
        )  # fmt: skip
    await session.flush()
    return await consents(me, session)
