from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit
from app.core.security import CurrentUser, SessionDep
from app.engines.eligibility import RuleError, decide, validate_rule
from app.engines.facts import load_facts
from app.engines.notify import notify
from app.engines.simulator import simulate
from app.models import Drive, EligibilityRuleVersion
from app.routers.deps import Officer
from app.schemas.api import (
    DriveDetail,
    DriveIn,
    DriveOut,
    PublishIn,
    PublishOut,
    RuleIn,
    RuleVersionOut,
    SimulationOut,
)

router = APIRouter(tags=["eligibility"])
IST = ZoneInfo("Asia/Kolkata")
DRAFT = "draft"


async def _drive(session: AsyncSession, drive_id: UUID, lock: bool = False) -> Drive:
    query = select(Drive).where(Drive.id == drive_id)
    drive = await session.scalar(query.with_for_update() if lock else query)
    if drive is None:
        raise HTTPException(404, "Drive not found")
    return drive


def _policy(body: RuleIn, drive: Drive) -> dict:
    """Tier and pay come from the stored drive, so a client cannot misstate them."""
    try:
        validate_rule(body.json_logic_rule)
    except RuleError as exc:
        raise HTTPException(422, str(exc)) from exc
    return body.offer_policy.model_dump() | {
        "drive_tier": drive.offer_tier,
        "drive_ctc_lpa": float(drive.ctc_lpa),
    }


def _record(version: EligibilityRuleVersion, rule: dict, policy: dict, result: dict) -> None:
    ratio = result["four_fifths_ratio"]
    version.json_logic_rule = rule
    version.offer_policy_json = policy
    version.simulated_qualified_count = result["qualified_count"]
    version.simulated_excluded_count = result["excluded_count"]
    version.four_fifths_ratio = None if ratio is None else Decimal(f"{ratio:.4f}")
    version.four_fifths_pass = result["four_fifths_pass"]
    version.fairness_json = result["fairness"]


@router.post("/eligibility/simulate")
async def simulate_rule(body: RuleIn, _: Officer, session: SessionDep) -> SimulationOut:
    policy = _policy(body, await _drive(session, body.drive_id))
    return simulate(await load_facts(session), body.json_logic_rule, policy)


@router.post("/eligibility/draft")
async def save_draft(body: RuleIn, officer: Officer, session: SessionDep) -> RuleVersionOut:
    drive = await _drive(session, body.drive_id, lock=True)
    policy = _policy(body, drive)
    version = await session.scalar(
        select(EligibilityRuleVersion).where(
            EligibilityRuleVersion.drive_id == drive.id, EligibilityRuleVersion.version_tag == DRAFT
        )
    )
    if version is None:
        version = EligibilityRuleVersion(
            tenant_id=drive.tenant_id, drive_id=drive.id, version_tag=DRAFT
        )
    result = simulate(await load_facts(session), body.json_logic_rule, policy)
    _record(version, body.json_logic_rule, policy, result)
    session.add(version)
    if drive.status == "DRAFT":
        drive.status = "SIMULATED"
    await session.flush()
    await append_audit(
        session, tenant_id=drive.tenant_id, action_type="RULE_DRAFT_SAVED", entity_type="drive",
        entity_id=drive.id, actor_user_id=officer.id, actor_role=officer.role,
        payload={"rule": body.json_logic_rule, "policy": policy},
    )  # fmt: skip
    return version


@router.post("/eligibility/publish")
async def publish_rule(body: PublishIn, officer: Officer, session: SessionDep) -> PublishOut:
    drive = await _drive(session, body.drive_id, lock=True)
    if drive.status == "COMPLETED" or drive.drive_date < datetime.now(IST).date():
        raise HTTPException(409, "This drive is over, so its rule cannot change")
    policy = _policy(body, drive)
    cohort = await load_facts(session)
    result = simulate(cohort, body.json_logic_rule, policy)
    if not result["four_fifths_pass"] and not body.reason:
        raise HTTPException(
            422, "The fairness check did not pass. Give a written reason to publish anyway"
        )
    published = await session.scalar(
        select(func.count())
        .select_from(EligibilityRuleVersion)
        .where(
            EligibilityRuleVersion.drive_id == drive.id,
            EligibilityRuleVersion.published_at.is_not(None),
        )
    )
    version = EligibilityRuleVersion(
        tenant_id=drive.tenant_id, drive_id=drive.id, version_tag=f"v1.{published}",
        published_by_user_id=officer.id, published_at=datetime.now(UTC),
        publish_reason=body.reason,
    )  # fmt: skip
    _record(version, body.json_logic_rule, policy, result)
    session.add(version)
    await session.flush()
    draft = await session.scalar(
        select(EligibilityRuleVersion).where(
            EligibilityRuleVersion.drive_id == drive.id, EligibilityRuleVersion.version_tag == DRAFT
        )
    )
    if draft:
        await session.delete(draft)
    drive.active_rule_version_id, drive.status = version.id, "PUBLISHED"
    await session.flush()
    eligible = [s for s in cohort if decide(body.json_logic_rule, policy, s).eligible]
    notified = await notify(
        session, drive.tenant_id, [s["user_id"] for s in eligible], f"drive:{version.id}",
        f"You qualify for {drive.company_name}",
        f"{drive.role_title}, {drive.ctc_lpa} LPA, on {drive.drive_date:%d %b %Y}.",
        "/student/drives",
    )  # fmt: skip
    entry = await append_audit(
        session, tenant_id=drive.tenant_id, action_type="RULE_PUBLISHED", entity_type="drive",
        entity_id=drive.id, actor_user_id=officer.id, actor_role=officer.role,
        payload={
            "version": version.version_tag, "rule": body.json_logic_rule, "policy": policy,
            "qualified": result["qualified_count"], "excluded": result["excluded_count"],
            "fairness": result["fairness"]["status"], "ratio": result["four_fifths_ratio"],
            "reason": body.reason,
        },
    )  # fmt: skip
    return PublishOut(
        version=RuleVersionOut.model_validate(version), simulation=result,
        audit_hash=entry.entry_hash, notified=notified,
    )  # fmt: skip


@router.get("/drives")
async def list_drives(
    user: CurrentUser, session: SessionDep, start: date | None = None, end: date | None = None
) -> list[DriveOut]:
    query = select(Drive).order_by(Drive.drive_date, Drive.slot_start).limit(200)
    if user.role not in ("TPO_OFFICER", "COLLEGE_ADMIN", "FACULTY"):
        query = query.where(Drive.status == "PUBLISHED")
    if user.role == "RECRUITER":
        query = query.where(Drive.company_name == user.company_name)
    if start:
        query = query.where(Drive.drive_date >= start)
    if end:
        query = query.where(Drive.drive_date <= end)
    return list(await session.scalars(query))


@router.post("/drives", status_code=201)
async def create_drive(body: DriveIn, officer: Officer, session: SessionDep) -> DriveOut:
    if body.slot_start.tzinfo is None or body.slot_end.tzinfo is None:
        raise HTTPException(422, "Slot times need a time zone")
    if body.slot_end <= body.slot_start:
        raise HTTPException(422, "The slot must end after it starts")
    if body.slot_start <= datetime.now(UTC):
        raise HTTPException(422, "The slot must be in the future")
    clash = await session.scalar(
        select(Drive).where(Drive.slot_start < body.slot_end, Drive.slot_end > body.slot_start)
    )
    if clash:
        raise HTTPException(409, f"This slot overlaps the {clash.company_name} drive")
    drive = Drive(
        tenant_id=officer.tenant_id, drive_date=body.slot_start.astimezone(IST).date(),
        **body.model_dump(exclude={"ctc_lpa"}), ctc_lpa=Decimal(str(body.ctc_lpa)),
    )  # fmt: skip
    session.add(drive)
    await session.flush()
    await session.refresh(drive)
    await append_audit(
        session, tenant_id=officer.tenant_id, action_type="DRIVE_CREATED", entity_type="drive",
        entity_id=drive.id, actor_user_id=officer.id, actor_role=officer.role,
        payload=body.model_dump(mode="json"),
    )  # fmt: skip
    return drive


@router.get("/drives/{drive_id}")
async def get_drive(drive_id: UUID, _: Officer, session: SessionDep) -> DriveDetail:
    drive = await _drive(session, drive_id)
    versions = list(
        await session.scalars(
            select(EligibilityRuleVersion)
            .where(EligibilityRuleVersion.drive_id == drive_id)
            .order_by(EligibilityRuleVersion.published_at.desc())
        )
    )
    return DriveDetail(
        **DriveOut.model_validate(drive).model_dump(),
        active_rule=next((v for v in versions if v.id == drive.active_rule_version_id), None),
        draft_rule=next((v for v in versions if v.version_tag == DRAFT), None),
        history=[v for v in versions if v.published_at],
    )
