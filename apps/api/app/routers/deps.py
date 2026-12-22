from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select

from app.core.security import SessionDep, require_roles
from app.engines.facts import is_onboarded
from app.models import SkillCatalog, Student, User

Officer = Annotated[User, Depends(require_roles("TPO_OFFICER", "COLLEGE_ADMIN"), scope="function")]
Mentor = Annotated[User, Depends(require_roles("FACULTY", "TPO_OFFICER"), scope="function")]
Recruiter = Annotated[User, Depends(require_roles("RECRUITER"), scope="function")]
StudentUser = Annotated[User, Depends(require_roles("STUDENT"), scope="function")]


async def _me(user: StudentUser, session: SessionDep) -> Student:
    """The signed-in student's own row. Student endpoints never take a student id."""
    student = await session.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No student record")
    return student


Me = Annotated[Student, Depends(_me, scope="function")]


async def _onboarded(me: Me) -> Student:
    if not is_onboarded(me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "PARENTAL_CONSENT_REQUIRED")
    return me


OnboardedMe = Annotated[Student, Depends(_onboarded, scope="function")]


async def skill_named(session: SessionDep, name: str) -> SkillCatalog:
    skill = await session.scalar(select(SkillCatalog).where(SkillCatalog.name == name))
    if skill is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown skill")
    return skill
