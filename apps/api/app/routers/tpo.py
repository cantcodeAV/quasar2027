from collections import defaultdict
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import ColumnElement, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit, verify_chain
from app.core.security import SessionDep
from app.engines import agents, hitl, predictor
from app.engines.facts import VERIFIED, readiness_inputs
from app.engines.kpis import six_kpis, workshop_trends
from app.engines.notify import notify
from app.engines.profile import build_profile, outcomes
from app.models import (
    AccountRequest,
    AuditLog,
    CompanyPlaybook,
    ConsentRecord,
    Credential,
    Drive,
    EligibilityAppeal,
    EligibilityRuleVersion,
    HitlProposal,
    JobDescription,
    RecruiterFeedback,
    Shortlist,
    SkillCatalog,
    Student,
    StudentSkill,
    Tenant,
    User,
)
from app.routers.deps import Officer
from app.schemas.api import (
    AgentRun,
    AllocateIn,
    AppealDecision,
    AppealOut,
    AuditCheck,
    AuditPage,
    DashboardOut,
    Message,
    Note,
    ParentalConsentIn,
    ProfileOut,
    ProposalDecision,
    ProposalOut,
    StudentPage,
)

router = APIRouter(prefix="/tpo", tags=["tpo"])
IST = ZoneInfo("Asia/Kolkata")


async def _coverage(session: AsyncSession) -> tuple[dict[str, int], dict[str, dict[str, int]]]:
    """Verified counts per skill, and per branch and skill."""
    rows = await session.execute(
        select(SkillCatalog.name, Student.branch, func.count())
        .join(StudentSkill, StudentSkill.skill_id == SkillCatalog.id)
        .join(Student, Student.id == StudentSkill.student_id)
        .where(VERIFIED)
        .group_by(SkillCatalog.name, Student.branch)
    )
    total: dict[str, int] = defaultdict(int)
    by_branch: dict[str, dict[str, int]] = defaultdict(dict)
    for skill, branch, count in rows:
        total[skill] += count
        by_branch[branch][skill] = count
    return total, by_branch


async def _forecast(session: AsyncSession) -> dict:
    history, synthetic = await outcomes(session)
    return predictor.forecast(await readiness_inputs(session), history, synthetic)


@router.get("/dashboard")
async def dashboard(officer: Officer, session: SessionDep) -> DashboardOut:
    tenant = await session.get(Tenant, officer.tenant_id)
    sizes = dict(
        (await session.execute(select(Student.branch, func.count()).group_by(Student.branch))).all()
    )
    cohort = sum(sizes.values())
    total, by_branch = await _coverage(session)
    jobs = list(await session.scalars(select(JobDescription.required_skills_json)))
    gaps = agents.skill_gaps(jobs, total, cohort) if jobs else []
    forecast = await _forecast(session)
    upcoming = Drive.drive_date >= datetime.now(IST).date()
    fairness = await session.execute(
        select(Drive, EligibilityRuleVersion)
        .join(EligibilityRuleVersion, EligibilityRuleVersion.id == Drive.active_rule_version_id)
        .where(Drive.status == "PUBLISHED", upcoming)
        .order_by(Drive.drive_date)
    )

    async def count(query) -> int:
        return await session.scalar(query)

    pending = select(HitlProposal).where(HitlProposal.status == "PENDING")
    return DashboardOut(
        college=tenant.name,
        cohort=cohort,
        kpis=await six_kpis(session),
        forecast=forecast
        | {
            "at_risk_count": len(forecast["at_risk_ids"]),
            "flagged_count": await count(
                select(func.count()).select_from(Student).where(Student.at_risk_flag)
            ),
        },
        skill_gaps=gaps,
        trends=await workshop_trends(session),
        coverage=[
            {
                "branch": b,
                "skills": {g["skill"]: by_branch[b].get(g["skill"], 0) / n for g in gaps},
            }
            for b, n in sorted(sizes.items())
        ],
        fairness=[
            {
                "drive_id": d.id,
                "company_name": d.company_name,
                "status": (r.fairness_json or {}).get("status"),
                "ratio": r.four_fifths_ratio,
            }
            for d, r in fairness
        ],
        pending=list(
            await session.scalars(pending.order_by(HitlProposal.created_at.desc()).limit(4))
        ),
        pending_count=await count(select(func.count()).select_from(pending.subquery())),
        open_appeals=await count(
            select(func.count())
            .select_from(EligibilityAppeal)
            .where(EligibilityAppeal.status == "OPEN")
        ),
        account_requests=await count(
            select(func.count()).where(AccountRequest.status == "PENDING")
        ),
        drives=list(
            await session.scalars(select(Drive).where(upcoming).order_by(Drive.drive_date).limit(5))
        ),
        audit=list(await session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(5))),
    )


@router.get("/students")
async def students(
    _: Officer,
    session: SessionDep,
    q: Annotated[str, Query(max_length=80)] = "",
    branch: str | None = None,
    filter: Literal["all", "at_risk", "minor", "placed"] = "all",
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> StudentPage:
    forecast = await _forecast(session)
    query = select(Student, User.full_name).join(User, User.id == Student.user_id)
    if q.strip():
        term = q.strip()
        query = query.where(
            or_(
                User.full_name.icontains(term, autoescape=True),
                Student.roll_number.icontains(term, autoescape=True),
            )
        )
    if branch:
        query = query.where(Student.branch == branch)
    if filter == "at_risk":
        query = query.where(Student.id.in_(forecast["at_risk_ids"]))
    elif filter == "minor":
        query = query.where(Student.is_minor)
    elif filter == "placed":
        query = query.where(Student.offer_count > 0)
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = (
        await session.execute(query.order_by(Student.roll_number).limit(limit).offset(offset))
    ).all()
    skills = defaultdict(list)
    for sid, name in await session.execute(
        select(StudentSkill.student_id, SkillCatalog.name)
        .join(SkillCatalog, SkillCatalog.id == StudentSkill.skill_id)
        .where(VERIFIED, StudentSkill.student_id.in_([s.id for s, _ in rows]))
        .order_by(SkillCatalog.name)
    ):
        skills[sid].append(name)
    copied = (
        "id", "roll_number", "branch", "cgpa", "active_backlogs", "current_offer_tier",
        "at_risk_flag", "is_minor", "parental_consent_verified",
    )  # fmt: skip
    return StudentPage(
        total=total,
        items=[
            {k: getattr(s, k) for k in copied}
            | {
                "name": name,
                "verified_skills": skills[s.id],
                "readiness_score": forecast["students"][s.id]["score"],
            }
            for s, name in rows
        ],
    )


async def _student(session: AsyncSession, student_id: UUID) -> Student:
    student = await session.get(Student, student_id)
    if student is None:
        raise HTTPException(404, "Student not found")
    return student


@router.get("/students/{student_id}")
async def student_detail(student_id: UUID, _: Officer, session: SessionDep) -> ProfileOut:
    return await build_profile(session, await _student(session, student_id))


@router.post("/students/{student_id}/parental-consent")
async def parental_consent(
    student_id: UUID, body: ParentalConsentIn, officer: Officer, session: SessionDep
) -> Message:
    """Record that an officer checked a guardian's consent offline, or withdraw it."""
    student = await _student(session, student_id)
    if not student.is_minor:
        raise HTTPException(409, "Parental consent applies only to students under 18")
    now = datetime.now(UTC)
    await session.execute(
        update(ConsentRecord)
        .where(
            ConsentRecord.student_id == student.id,
            ConsentRecord.scope == "PARENTAL_CONSENT",
            ConsentRecord.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    if body.verified:
        session.add(
            ConsentRecord(
                tenant_id=student.tenant_id, student_id=student.id, scope="PARENTAL_CONSENT",
                granted=True, granted_at=now,
            )
        )  # fmt: skip
    student.parental_consent_verified = body.verified
    await append_audit(
        session, tenant_id=student.tenant_id, entity_type="student", entity_id=student.id,
        action_type="PARENTAL_CONSENT_VERIFIED" if body.verified else "PARENTAL_CONSENT_WITHDRAWN",
        actor_user_id=officer.id, actor_role=officer.role, payload={"note": body.note},
    )  # fmt: skip
    return Message(message="Consent recorded" if body.verified else "Consent withdrawn")


@router.post("/credentials/{credential_id}/revoke")
async def revoke_credential(
    credential_id: UUID, body: dict[Literal["note"], Note], officer: Officer, session: SessionDep
) -> Message:
    credential = await session.get(Credential, credential_id, with_for_update=True)
    if credential is None:
        raise HTTPException(404, "Credential not found")
    if credential.revoked_at:
        raise HTTPException(409, "Already revoked")
    credential.revoked_at = datetime.now(UTC)
    # The skill goes back to unverified: a revoked proof must not keep opening drives.
    await session.execute(
        update(StudentSkill)
        .where(
            StudentSkill.student_id == credential.student_id,
            StudentSkill.skill_id == credential.skill_id,
        )
        .values(state="EVIDENCE_LINKED", w3c_vc_json=None, verified_at=None, expires_at=None)
    )
    await append_audit(
        session, tenant_id=officer.tenant_id, action_type="CREDENTIAL_REVOKED",
        entity_type="credential", entity_id=credential.id, actor_user_id=officer.id,
        actor_role=officer.role, payload={"note": body.get("note")},
    )  # fmt: skip
    return Message(message="Credential revoked")


# --- approvals ---------------------------------------------------------------------------------


@router.get("/hitl")
async def proposals(
    _: Officer, session: SessionDep, status: Literal["PENDING", "DECIDED"] = "PENDING"
) -> list[ProposalOut]:
    pending = HitlProposal.status == "PENDING"
    return list(
        await session.scalars(
            select(HitlProposal)
            .where(pending if status == "PENDING" else ~pending)
            .order_by(HitlProposal.created_at.desc())
            .limit(100)
        )
    )


@router.post("/hitl/{proposal_id}/decide")
async def decide_proposal(
    proposal_id: UUID, body: ProposalDecision, officer: Officer, session: SessionDep
) -> Message:
    proposal = await session.get(HitlProposal, proposal_id, with_for_update=True)
    if proposal is None:
        raise HTTPException(404, "Proposal not found")
    if proposal.status != "PENDING":
        raise HTTPException(409, "This proposal has already been decided")
    if proposal.proposal_type == "ALLOCATE_DRIVE" and body.decision == "APPROVED":
        start, end = (
            datetime.fromisoformat(proposal.payload_json[k]) for k in ("slot_start", "slot_end")
        )
        if await session.scalar(
            select(Drive.id).where(Drive.slot_start < end, Drive.slot_end > start).limit(1)
        ):
            raise HTTPException(409, "Another drive now uses this slot. Override and run it again")
    effect = await hitl.decide(session, proposal, officer, body.decision == "APPROVED", body.note)
    return Message(message=effect)


async def appeal_rows(session: AsyncSession, *where: ColumnElement[bool]) -> list[AppealOut]:
    rows = await session.execute(
        select(EligibilityAppeal, Drive, EligibilityRuleVersion.version_tag, User.full_name)
        .join(Drive, Drive.id == EligibilityAppeal.drive_id)
        .join(
            EligibilityRuleVersion, EligibilityRuleVersion.id == EligibilityAppeal.rule_version_id
        )
        .join(Student, Student.id == EligibilityAppeal.student_id)
        .join(User, User.id == Student.user_id)
        .where(*where)
        .order_by(EligibilityAppeal.status == "OPEN", EligibilityAppeal.resolved_at.desc())
        .limit(100)
    )
    return [
        AppealOut(
            id=a.id, drive_id=d.id, company_name=d.company_name, role_title=d.role_title,
            student_id=a.student_id, student_name=name, version_tag=tag, status=a.status,
            student_note=a.student_note, reasons=a.frozen_evaluation_json["reasons"],
            resolved_at=a.resolved_at,
        )
        for a, d, tag, name in rows
    ]  # fmt: skip


@router.get("/appeals")
async def appeals(
    _: Officer, session: SessionDep, status: Literal["OPEN", "DECIDED"] = "OPEN"
) -> list[AppealOut]:
    is_open = EligibilityAppeal.status == "OPEN"
    return await appeal_rows(session, is_open if status == "OPEN" else ~is_open)


@router.post("/appeals/{appeal_id}/decide")
async def decide_appeal(
    appeal_id: UUID, body: AppealDecision, officer: Officer, session: SessionDep
) -> Message:
    appeal = await session.get(EligibilityAppeal, appeal_id, with_for_update=True)
    if appeal is None:
        raise HTTPException(404, "Appeal not found")
    if appeal.status != "OPEN":
        raise HTTPException(409, "This appeal has already been decided")
    appeal.resolved_by_user_id, appeal.resolved_at = officer.id, datetime.now(UTC)
    appeal.status = body.decision
    student = await session.get(Student, appeal.student_id)
    drive = await session.get(Drive, appeal.drive_id)
    await notify(
        session, officer.tenant_id, [student.user_id], f"appeal:{appeal.id}",
        f"Your {drive.company_name} appeal was {body.decision.lower()}", body.note,
        "/student/drives",
    )  # fmt: skip
    await append_audit(
        session, tenant_id=officer.tenant_id, action_type=f"APPEAL_{body.decision}",
        entity_type="appeal", entity_id=appeal.id, actor_user_id=officer.id,
        actor_role=officer.role, payload={"note": body.note, "drive_id": appeal.drive_id},
    )  # fmt: skip
    return Message(message=f"Appeal {body.decision.lower()}")


# --- agents: they only ever add to the approval queue --------------------------------------------


async def _queue(session: AsyncSession, officer: User, found: list[dict], nothing: str) -> AgentRun:
    created = await hitl.store_proposals(session, officer, found)
    if created:
        message = f"{len(created)} proposal(s) added to Approvals"
    else:
        message = "Already waiting in Approvals" if found else nothing
    return AgentRun(created=len(created), message=message)


@router.post("/agents/run-gap-profiler")
async def run_gap_profiler(officer: Officer, session: SessionDep) -> AgentRun:
    verified, _ = await _coverage(session)
    inputs = {
        "jobs": list(await session.scalars(select(JobDescription.required_skills_json))),
        "verified": dict(verified),
        "cohort": await session.scalar(select(func.count()).select_from(Student)),
    }
    found = await agents.run_agent(agents.industry_gap_profiler, inputs)
    return await _queue(session, officer, found, "No skill gaps above the threshold")


@router.post("/agents/run-forecast")
async def run_forecast(officer: Officer, session: SessionDep) -> AgentRun:
    forecast = await _forecast(session)
    flagged = set(await session.scalars(select(Student.id).where(Student.at_risk_flag)))
    new = [i for i in forecast["at_risk_ids"] if i not in flagged]
    found = [
        {
            "agent_name": "PREDICTIVE_ANALYTICS",
            "proposal_type": "FLAG_AT_RISK",
            "title": f"Confirm {len(new)} At-Risk Student Mentorship Flags",
            "rationale": f"6-month forecast: {forecast['placement_forecast']}%",
            "payload_json": {"student_ids": [str(i) for i in new]},
        }
    ]
    return await _queue(session, officer, found if new else [], "No new at-risk students")


@router.post("/agents/allocate-drive")
async def allocate_drive(body: AllocateIn, officer: Officer, session: SessionDep) -> AgentRun:
    busy = await session.execute(
        select(Drive.slot_start, Drive.slot_end).where(Drive.slot_start.is_not(None))
    )
    inputs = body.model_dump() | {
        "today": datetime.now(IST).date(),
        "busy": [tuple(r) for r in busy],
    }
    found = await agents.run_agent(agents.drive_auto_allocator, inputs)
    return await _queue(session, officer, found, "No free slot on the dates offered")


@router.post("/agents/build-playbooks")
async def build_playbooks(officer: Officer, session: SessionDep) -> AgentRun:
    topics: dict[str, list] = defaultdict(list)
    for company, gaps in await session.execute(
        select(Drive.company_name, RecruiterFeedback.gap_topics_json)
        .join(Shortlist, Shortlist.id == RecruiterFeedback.shortlist_id)
        .join(Drive, Drive.id == Shortlist.drive_id)
    ):
        topics[company].append(gaps)
    books = [
        {
            "id": str(b.id),
            "company_name": b.company_name,
            "topics": b.recurring_topics_json,
            "feedback_topics": [t for gaps in topics[b.company_name] for t in gaps],
            "responses": len(topics[b.company_name]),
        }
        for b in await session.scalars(select(CompanyPlaybook))
    ]
    found = await agents.run_agent(agents.company_playbook_builder, {"playbooks": books})
    return await _queue(session, officer, found, "Feedback adds nothing new to the playbooks")


# --- audit -------------------------------------------------------------------------------------


@router.get("/audit")
async def audit(
    _: Officer,
    session: SessionDep,
    action: str | None = None,
    before: int | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> AuditPage:
    query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit + 1)
    if action:
        query = query.where(AuditLog.action_type.icontains(action, autoescape=True))
    if before:
        query = query.where(AuditLog.id < before)
    rows = list(await session.scalars(query))
    return AuditPage(
        items=rows[:limit], next_before=rows[limit - 1].id if len(rows) > limit else None
    )


@router.get("/audit/verify")
async def audit_verify(officer: Officer, session: SessionDep) -> AuditCheck:
    result = await verify_chain(session, officer.tenant_id)
    return AuditCheck(
        valid=result.valid, entries_checked=result.entries_checked, error=result.error
    )
