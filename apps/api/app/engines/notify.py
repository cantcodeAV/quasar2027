from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification, SkillCatalog, Student, StudentSkill


async def notify(
    session: AsyncSession, tenant_id: UUID, user_ids: list[UUID], key: str, title: str, body: str,
    link: str,
) -> int:  # fmt: skip
    """Send once per user and key, however often this is called."""
    if not user_ids:
        return 0
    rows = [
        {
            "id": uuid4(), "tenant_id": tenant_id, "user_id": user_id, "dedupe_key": key,
            "title": title, "body": body, "link": link,
        }
        for user_id in user_ids
    ]  # fmt: skip
    result = await session.execute(
        insert(Notification).on_conflict_do_nothing().returning(Notification.id), rows
    )
    return len(result.all())


async def notify_expiring_skills(session: AsyncSession, student: Student) -> None:
    now = datetime.now(UTC)
    rows = await session.execute(
        select(StudentSkill, SkillCatalog.name)
        .join(SkillCatalog, SkillCatalog.id == StudentSkill.skill_id)
        .where(
            StudentSkill.student_id == student.id,
            StudentSkill.state == "VERIFIED",
            StudentSkill.expires_at.between(now, now + timedelta(days=30)),
        )
    )
    for skill, name in rows.all():
        await notify(
            session, student.tenant_id, [student.user_id],
            f"expiring:{skill.id}:{skill.expires_at:%Y-%m-%d}", f"{name} expires soon",
            f"Your {name} verification ends on {skill.expires_at:%d %b %Y}.", "/student/skills",
        )  # fmt: skip
