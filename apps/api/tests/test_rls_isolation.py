import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.database import get_engine, get_sessionmaker, tenant_transaction
from app.models import Base, SkillEvidence, Student, StudentSkill, Tenant, User
from app.scripts.seed_demo import uid

A, B = uid("A"), uid("B")


async def test_app_role_cannot_bypass_rls():
    async with get_sessionmaker().begin() as s:
        row = (
            await s.execute(
                text(
                    "SELECT current_user::text AS name, rolsuper, rolbypassrls"
                    " FROM pg_roles WHERE rolname = current_user"
                )
            )
        ).one()
    assert tuple(row) == ("veriplace_app", False, False)


async def test_rls_cross_tenant_isolation():
    async with tenant_transaction(A) as s:
        assert await s.scalar(select(func.count()).select_from(Student)) == 320
        assert (
            await s.scalar(select(func.count()).select_from(Student).where(Student.tenant_id == B))
            == 0
        )
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_transaction(A) as s:
            s.add(User(tenant_id=B, email="x@b.example", full_name="X", role="STUDENT"))


async def test_cross_tenant_update_and_delete_touch_nothing():
    async with tenant_transaction(A) as s:
        for sql in (
            "UPDATE students SET cgpa = 1 WHERE tenant_id = :b",
            "DELETE FROM consent_records WHERE tenant_id = :b",
        ):
            assert (await s.execute(text(sql), {"b": B})).rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_transaction(A) as s:
            await s.execute(text("UPDATE job_descriptions SET tenant_id = :b"), {"b": B})


async def test_every_tenant_table_has_forced_rls_and_a_policy(admin):
    expected = {t.name for t in Base.metadata.tables.values() if "tenant_id" in t.c} | {"tenants"}
    rows = await admin.execute(
        text(
            "SELECT c.relname FROM pg_class c JOIN pg_policies p ON p.tablename = c.relname"
            " WHERE c.relrowsecurity AND c.relforcerowsecurity"
            " AND p.qual LIKE '%app.current_tenant_id%' AND p.with_check IS NOT NULL"
        )
    )
    assert set(rows.scalars()) == expected
    assert len(expected) == 23


async def test_no_tenant_context_returns_no_rows():
    async with get_sessionmaker().begin() as s:
        for model in (Tenant, User, Student, StudentSkill, SkillEvidence):
            assert await s.scalar(select(func.count()).select_from(model)) == 0


async def test_tenant_context_does_not_leak_through_pooled_connection():
    pid = text("SELECT pg_backend_pid()")
    async with get_engine().connect() as conn:
        async with conn.begin():
            await conn.execute(
                text("SELECT set_config('app.current_tenant_id', :t, true)"), {"t": str(A)}
            )
            assert await conn.scalar(text("SELECT count(*) FROM students")) == 320
            first = await conn.scalar(pid)
        async with conn.begin():
            assert await conn.scalar(pid) == first
            assert await conn.scalar(text("SELECT count(*) FROM students")) == 0


async def test_foreign_keys_reject_cross_tenant_reference(admin):
    """Runs as superuser, so only the composite foreign key can stop it."""
    student_b = await admin.scalar(select(Student).where(Student.tenant_id == B).limit(1))
    admin.add(StudentSkill(tenant_id=A, student_id=student_b.id, skill_id=uid("skill", "React")))
    with pytest.raises(IntegrityError, match="foreign key"):
        await admin.flush()


async def test_app_role_cannot_write_reference_data():
    for sql in ("DELETE FROM skills_catalog", "UPDATE tenants SET name = 'x'"):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with tenant_transaction(A) as s:
                await s.execute(text(sql))
