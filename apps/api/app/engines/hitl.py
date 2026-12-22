"""The only place an approved proposal changes live data. Called by T&P endpoints alone."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import append_audit
from app.engines.notify import notify
from app.models import CompanyPlaybook, Drive, HitlProposal, Student, User


async def store_proposals(session: AsyncSession, actor: User, proposals: list[dict]) -> list[UUID]:
    """Queue agent output as PENDING, skipping any title already waiting for a decision."""
    waiting = set(
        await session.scalars(select(HitlProposal.title).where(HitlProposal.status == "PENDING"))
    )
    created = []
    for data in proposals:
        if data["title"] in waiting:
            continue
        row = HitlProposal(tenant_id=actor.tenant_id, **data)
        session.add(row)
        await session.flush()
        created.append(row.id)
        await append_audit(
            session,
            tenant_id=actor.tenant_id,
            action_type="PROPOSAL_CREATED",
            entity_type="hitl_proposal",
            entity_id=row.id,
            actor_user_id=actor.id,
            actor_role="AGENT",
            payload={"agent": row.agent_name, "title": row.title},
        )
    return created


async def apply(session: AsyncSession, proposal: HitlProposal) -> str:
    """Carry out an approved proposal and say what was done."""
    data = proposal.payload_json
    match proposal.proposal_type:
        case "FLAG_AT_RISK":
            ids = [UUID(i) for i in data["student_ids"]]
            result = await session.execute(
                update(Student).where(Student.id.in_(ids)).values(at_risk_flag=True)
            )
            return f"{result.rowcount} students flagged for mentorship"
        case "SCHEDULE_BOOTCAMP":
            users = await session.scalars(
                select(Student.user_id).where(Student.branch.in_(data["branches"]))
            )
            count = await notify(
                session, proposal.tenant_id, list(users), f"bootcamp:{proposal.id}",
                f"{data['skill']} bootcamp planned",
                f"The placement cell approved a pre-season {data['skill']} bootcamp.",
                "/student/skills",
            )  # fmt: skip
            return f"{count} students notified"
        case "ALLOCATE_DRIVE":
            start = datetime.fromisoformat(data["slot_start"])
            drive = Drive(
                tenant_id=proposal.tenant_id, company_name=data["company_name"],
                role_title=data["role_title"], offer_tier=data["offer_tier"],
                ctc_lpa=Decimal(str(data["ctc_lpa"])), drive_date=start.date(),
                slot_start=start, slot_end=datetime.fromisoformat(data["slot_end"]),
            )  # fmt: skip
            session.add(drive)
            await session.flush()
            return "Draft drive created"
        case "UPDATE_PLAYBOOK":
            book = await session.get(CompanyPlaybook, UUID(data["playbook_id"]))
            merged = [*book.recurring_topics_json, *data["add_topics"]]
            book.recurring_topics_json = list(dict.fromkeys(merged))
            return "Playbook updated"
        case _:
            return "Recorded"


async def decide(
    session: AsyncSession, proposal: HitlProposal, officer: User, approve: bool, note: str
) -> str:
    effect = await apply(session, proposal) if approve else "No change made"
    proposal.status = "APPROVED" if approve else "OVERRIDDEN"
    proposal.reviewer_user_id = officer.id
    proposal.reviewer_note = note
    proposal.decided_at = datetime.now(UTC)
    await append_audit(
        session,
        tenant_id=officer.tenant_id,
        action_type=f"PROPOSAL_{proposal.status}",
        entity_type="hitl_proposal",
        entity_id=proposal.id,
        actor_user_id=officer.id,
        actor_role=officer.role,
        payload={"title": proposal.title, "note": note, "effect": effect},
    )
    return effect
