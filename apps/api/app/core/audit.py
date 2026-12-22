"""Tamper-evident audit trail: one SHA-256 hash chain per tenant.

entry_hash = sha256(prev_hash + canonical_json(entry))

Appends are serialised by a per-tenant advisory lock. A database trigger independently rejects
any row that does not extend the chain head, and keeps that head in `audit_chain_heads`, which
the app role can only read. Someone with full superuser access could still rewrite both tables;
catching that needs the head hash exported to a separate system.
"""

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditChainHead, AuditLog

GENESIS_HASH = "0" * 64


@dataclass(frozen=True)
class ChainResult:
    valid: bool
    entries_checked: int
    error: str | None = None


def _normalise(value: Any) -> Any:
    """Reduce to JSON types that survive a JSONB round trip unchanged."""
    if isinstance(value, dict):
        return {str(k): _normalise(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_normalise(v) for v in value]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("audit payloads cannot contain NaN or infinity")
        return int(value) if value.is_integer() else value
    if isinstance(value, UUID | Decimal):
        return str(value)
    if isinstance(value, date):  # also covers datetime
        return value.isoformat()
    return value


def _entry_hash(entry: AuditLog) -> str:
    body = {
        "tenant_id": str(entry.tenant_id),
        "actor_user_id": str(entry.actor_user_id) if entry.actor_user_id else None,
        "actor_role": entry.actor_role,
        "action_type": entry.action_type,
        "entity_type": entry.entity_type,
        "entity_id": entry.entity_id,
        "payload": _normalise(entry.payload_json),
        "created_at": entry.created_at.astimezone(UTC).isoformat(),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((entry.prev_hash + canonical).encode()).hexdigest()


async def append_audit(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    action_type: str,
    entity_type: str,
    entity_id: str | UUID | None = None,
    actor_user_id: UUID | None = None,
    actor_role: str = "SYSTEM",
    payload: dict[str, Any] | None = None,
) -> AuditLog:
    """Append in the caller's transaction, so the event and the change commit together."""
    # Must be its own statement: the head read below then sees the previous holder's commit.
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('audit:' || :tid, 0))"),
        {"tid": str(tenant_id)},
    )
    head = await session.scalar(
        select(AuditChainHead.last_hash).where(AuditChainHead.tenant_id == tenant_id)
    )
    entry = AuditLog(
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action_type=action_type,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        payload_json=_normalise(payload or {}),
        prev_hash=head or GENESIS_HASH,
        created_at=datetime.now(UTC),
    )
    entry.entry_hash = _entry_hash(entry)
    session.add(entry)
    await session.flush()
    return entry


async def verify_chain(session: AsyncSession, tenant_id: UUID) -> ChainResult:
    """Recompute every hash for the tenant and compare the end with the stored head."""
    # Read the head first and stop there, so entries appended meanwhile are not a mismatch.
    head = (
        await session.execute(
            select(
                AuditChainHead.last_hash, AuditChainHead.last_entry_id, AuditChainHead.entry_count
            ).where(AuditChainHead.tenant_id == tenant_id)
        )
    ).one_or_none()
    query = select(AuditLog).where(AuditLog.tenant_id == tenant_id).order_by(AuditLog.id)
    if head:
        query = query.where(AuditLog.id <= head.last_entry_id)

    prev, checked = GENESIS_HASH, 0
    rows = await session.stream_scalars(
        query.execution_options(yield_per=500, populate_existing=True)
    )
    async for entry in rows:
        checked += 1
        if entry.prev_hash != prev:
            return ChainResult(False, checked, f"entry {entry.id}: broken link")
        if _entry_hash(entry) != entry.entry_hash:
            return ChainResult(False, checked, f"entry {entry.id}: content does not match hash")
        prev = entry.entry_hash

    if head is None:
        return ChainResult(checked == 0, checked, "chain head is missing" if checked else None)
    if prev != head.last_hash or checked != head.entry_count:
        return ChainResult(False, checked, "log does not end at the recorded chain head")
    return ChainResult(True, checked)
