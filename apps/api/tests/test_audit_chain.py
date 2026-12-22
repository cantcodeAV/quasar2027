import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.audit import append_audit, verify_chain
from app.core.database import tenant_transaction
from app.models import AuditLog
from app.scripts.seed_demo import uid

A, B = uid("A"), uid("B")


async def add(tenant=A, **payload) -> AuditLog:
    async with tenant_transaction(tenant) as s:
        return await append_audit(
            s, tenant_id=tenant, action_type="TEST", entity_type="test", payload=payload
        )


async def verify(tenant=A):
    async with tenant_transaction(tenant) as s:
        return await verify_chain(s, tenant)


async def test_audit_log_hash_chain_tamper_detection():
    before = (await verify()).entries_checked
    for n in range(3):
        await add(n=n)
    result = await verify()
    assert result.valid
    assert result.entries_checked == before + 3
    # The app role has no privilege at all; the trigger stops even a superuser (next test).
    for sql in (
        "UPDATE audit_log SET action_type = 'X'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
        "UPDATE audit_chain_heads SET entry_count = 0",
    ):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with tenant_transaction(A) as s:
                await s.execute(text(sql))


@pytest.mark.parametrize(
    "sql",
    ["UPDATE audit_log SET action_type = 'X'", "DELETE FROM audit_log", "TRUNCATE audit_log"],
)
async def test_trigger_blocks_superuser_mutation(admin, sql):
    with pytest.raises(DBAPIError, match="append-only"):
        await admin.execute(text(sql))


@pytest.mark.parametrize(
    "sql",
    [
        # changed content, deleted newest entry, deleted middle entry, deleted everything
        "UPDATE audit_log SET payload_json = '{\"n\": 99}' WHERE id ="
        " (SELECT max(id) FROM audit_log WHERE tenant_id = :t)",
        "DELETE FROM audit_log WHERE id = (SELECT max(id) FROM audit_log WHERE tenant_id = :t)",
        "DELETE FROM audit_log WHERE id = (SELECT max(id) - 1 FROM audit_log WHERE tenant_id = :t)",
        "DELETE FROM audit_log WHERE tenant_id = :t",
    ],
)
async def test_verify_detects_tampering_with_triggers_disabled(admin, sql):
    for n in range(3):
        await add(n=n)
    await admin.execute(text("ALTER TABLE audit_log DISABLE TRIGGER USER"))
    assert (await verify_chain(admin, A)).valid
    assert (await admin.execute(text(sql), {"t": A})).rowcount > 0
    assert not (await verify_chain(admin, A)).valid  # the fixture rolls everything back


async def test_parallel_appends_keep_one_valid_chain():
    before = (await verify()).entries_checked
    await asyncio.gather(*(add(n=n) for n in range(50)))
    result = await verify()
    assert result.valid, result.error
    assert result.entries_checked == before + 50


async def test_database_rejects_a_forked_entry(admin):
    entry = await add(n=1)
    await add(n=2)
    with pytest.raises(DBAPIError, match="does not extend the chain head"):
        await admin.execute(
            text(
                "INSERT INTO audit_log (tenant_id, actor_role, action_type, entity_type,"
                " payload_json, prev_hash, entry_hash, created_at)"
                " VALUES (:t, 'X', 'X', 'X', '{}', :prev, repeat('a', 64), now())"
            ),
            {"t": A, "prev": entry.entry_hash},
        )


async def test_chains_are_separate_per_tenant():
    before = (await verify(B)).entries_checked
    await add(n=1)
    assert (await verify(B)).entries_checked == before


async def test_payload_hash_survives_jsonb_round_trip():
    await add(tiny=1e-7, big=1e20, whole=7.0, neg=-0.0, text="नमस्ते", nested={"b": [1.5, None]})
    result = await verify()
    assert result.valid, result.error


async def test_rolled_back_change_leaves_no_entry():
    before = (await verify()).entries_checked
    with pytest.raises(RuntimeError):
        async with tenant_transaction(A) as s:
            await append_audit(s, tenant_id=A, action_type="TEST", entity_type="test")
            raise RuntimeError
    result = await verify()
    assert result.valid
    assert result.entries_checked == before
