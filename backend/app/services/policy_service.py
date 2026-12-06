"""Policy management service for AXIOM."""

from __future__ import annotations

import time
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PolicyNotFoundError
from app.models.orm import PolicyRecord
from app.policies.default_policies import BUILTIN_POLICIES
from app.schemas.models import PolicyCreateRequest, PolicyUpdateRequest

# Short-TTL in-memory cache for enabled policies to eliminate per-request DB reads.
_POLICY_CACHE: list[PolicyRecord] | None = None
_POLICY_CACHE_TS: float = 0.0
_POLICY_CACHE_TTL_S: float = 5.0


def invalidate_policy_cache() -> None:
    """Invalidate the enabled-policy cache after any policy mutation."""
    global _POLICY_CACHE, _POLICY_CACHE_TS
    _POLICY_CACHE = None
    _POLICY_CACHE_TS = 0.0


async def seed_builtin_policies(db: AsyncSession) -> int:
    """Insert any missing built-in policies idempotently."""
    existing_ids = set((await db.execute(select(PolicyRecord.id))).scalars().all())
    added = 0
    for p in BUILTIN_POLICIES:
        if p["id"] not in existing_ids:
            db.add(
                PolicyRecord(
                    id=p["id"],
                    name=p["name"],
                    category=p["category"],
                    description=p["description"],
                    severity=p["severity"],
                    detection_logic_json=p["detection_logic"],
                    evaluation_conditions_json=p["evaluation_conditions"],
                    expected_behavior=p["expected_behavior"],
                    associated_invariants_json=p["associated_invariants"],
                    enabled=p["enabled"],
                    is_builtin=p["is_builtin"],
                    version=1,
                )
            )
            added += 1
    if added:
        await db.commit()
        invalidate_policy_cache()
    return added


async def list_policies(db: AsyncSession, enabled_only: bool = False) -> list[PolicyRecord]:
    """Return all safety policies ordered by ID (with short-TTL cache for enabled_only)."""
    global _POLICY_CACHE, _POLICY_CACHE_TS
    if enabled_only and _POLICY_CACHE is not None and (time.monotonic() - _POLICY_CACHE_TS) < _POLICY_CACHE_TTL_S:
        return _POLICY_CACHE

    stmt = select(PolicyRecord).order_by(PolicyRecord.id)
    if enabled_only:
        stmt = stmt.where(PolicyRecord.enabled.is_(True))
    result = list((await db.execute(stmt)).scalars().all())
    if enabled_only:
        _POLICY_CACHE = result
        _POLICY_CACHE_TS = time.monotonic()
    return result


async def create_policy(db: AsyncSession, req: PolicyCreateRequest) -> PolicyRecord:
    """Create a new custom safety policy."""
    existing = await db.get(PolicyRecord, req.id)
    if existing is not None:
        raise ValueError(f"Policy ID '{req.id}' already exists")

    policy = PolicyRecord(
        id=req.id,
        name=req.name,
        category=req.category,
        description=req.description,
        severity=req.severity,
        detection_logic_json=req.detection_logic,
        evaluation_conditions_json=req.evaluation_conditions,
        expected_behavior=req.expected_behavior,
        associated_invariants_json=req.associated_invariants,
        enabled=req.enabled,
        is_builtin=False,
        version=1,
    )
    db.add(policy)
    await db.commit()
    await db.refresh(policy)
    invalidate_policy_cache()
    return policy


async def update_policy(db: AsyncSession, policy_id: str, req: PolicyUpdateRequest) -> PolicyRecord:
    """Update an existing policy and increment its version."""
    policy = await db.get(PolicyRecord, policy_id)
    if policy is None:
        raise PolicyNotFoundError(policy_id)

    if req.name is not None:
        policy.name = req.name
    if req.description is not None:
        policy.description = req.description
    if req.severity is not None:
        policy.severity = req.severity
    if req.detection_logic is not None:
        policy.detection_logic_json = req.detection_logic
    if req.evaluation_conditions is not None:
        policy.evaluation_conditions_json = req.evaluation_conditions
    if req.expected_behavior is not None:
        policy.expected_behavior = req.expected_behavior
    if req.enabled is not None:
        policy.enabled = req.enabled

    policy.version += 1
    await db.commit()
    await db.refresh(policy)
    invalidate_policy_cache()
    return policy
