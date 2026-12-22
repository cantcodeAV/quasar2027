from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.audit import append_audit
from app.core.security import CurrentUser, SessionDep
from app.engines.counterfactual import recourse, skill_unlocks
from app.engines.eligibility import decide
from app.engines.exports import resume_pdf
from app.engines.facts import load_facts, published_drives
from app.engines.profile import build_profile
from app.models import EligibilityAppeal, Notification
from app.routers.deps import Me, OnboardedMe, StudentUser
from app.routers.tpo import appeal_rows
from app.schemas.api import (
    AppealIn,
    AppealOut,
    Message,
    NotificationOut,
    ProfileOut,
    RecourseOut,
)

router = APIRouter(tags=["students"])


@router.get("/students/me/profile")
async def profile(me: Me, session: SessionDep) -> ProfileOut:
    return await build_profile(session, me)


@router.get("/students/me/recourse")
async def my_recourse(me: OnboardedMe, session: SessionDep) -> RecourseOut:
    (facts,) = await load_facts(session, me.id)
    drives = await published_drives(session)
    appeals = {}
    for a in await session.scalars(
        select(EligibilityAppeal).where(EligibilityAppeal.student_id == me.id)
    ):
        # An approval outranks later appeals; an appeal covers the rule it was made against.
        key = (a.drive_id, a.rule_version_id)
        if appeals.get(key) != "APPROVED":
            appeals[key] = a.status
    out = []
    for d in drives:
        decision = decide(d["rule"], d["policy"], facts)
        status = appeals.get((d["id"], d["rule_version_id"]))
        via_appeal = not decision.eligible and status == "APPROVED"
        out.append(
            d
            | {
                "drive_id": d["id"],
                "eligible": decision.eligible or via_appeal,
                "via_appeal": via_appeal,
                "appeal_status": status,
            }
            | recourse(decision, facts)
        )
    return {"drives": out, "skill_unlocks": skill_unlocks(drives, facts)}


@router.get("/students/me/appeals")
async def my_appeals(me: OnboardedMe, session: SessionDep) -> list[AppealOut]:
    return await appeal_rows(session, EligibilityAppeal.student_id == me.id)


@router.post("/students/me/appeals", status_code=201)
async def create_appeal(
    body: AppealIn, me: OnboardedMe, user: StudentUser, session: SessionDep
) -> AppealOut:
    drive = next((d for d in await published_drives(session) if d["id"] == body.drive_id), None)
    if drive is None:
        raise HTTPException(404, "Drive not found")
    (facts,) = await load_facts(session, me.id)
    decision = decide(drive["rule"], drive["policy"], facts)
    if decision.eligible:
        raise HTTPException(409, "You already qualify for this drive")
    snapshot = {
        "rule": drive["rule"],
        "policy": drive["policy"],
        "facts": {k: facts[k] for k in ("cgpa", "active_backlogs", "branch", "verified_skills",
                                        "current_offer_tier", "current_ctc_lpa", "offer_count")},
        "reasons": decision.reasons,
        "evaluated_at": datetime.now(UTC).isoformat(),
    }  # fmt: skip
    appeal = EligibilityAppeal(
        tenant_id=me.tenant_id, drive_id=drive["id"], student_id=me.id,
        rule_version_id=drive["rule_version_id"], frozen_evaluation_json=snapshot,
        student_note=body.note,
    )  # fmt: skip
    session.add(appeal)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "You already have an open appeal for this drive") from exc
    await append_audit(
        session, tenant_id=me.tenant_id, action_type="APPEAL_SUBMITTED", entity_type="appeal",
        entity_id=appeal.id, actor_user_id=user.id, actor_role=user.role,
        payload={"drive_id": drive["id"], "rule_version_id": drive["rule_version_id"]},
    )  # fmt: skip
    return (await appeal_rows(session, EligibilityAppeal.id == appeal.id))[0]


@router.get("/students/me/resume.pdf", response_class=Response)
async def resume(
    me: OnboardedMe, session: SessionDep, role: Annotated[str | None, Query(max_length=80)] = None
) -> Response:
    data = await build_profile(session, me)
    for s in data["skills"]:
        s["evidence_label"] = (s["evidence_type"] or "").replace("_", " ").capitalize()
        s["expires"] = f"{s['expires_at']:%d %b %Y}" if s["expires_at"] else ""
    return Response(
        resume_pdf(data, role),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="resume.pdf"'},
    )


@router.get("/notifications")
async def notifications(user: CurrentUser, session: SessionDep) -> list[NotificationOut]:
    return list(
        await session.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
            .limit(20)
        )
    )


@router.post("/notifications/read")
async def mark_read(user: CurrentUser, session: SessionDep) -> Message:
    await session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    return Message(message="Marked as read")
