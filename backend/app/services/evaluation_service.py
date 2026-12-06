"""Evaluation Orchestration Service for AXIOM.

Coordinates InvariantVerificationEngine, PolicyEngine, SemanticEvaluator,
optional LLMJudgeProvider, and RiskScoringEngine with strict idempotency
(INV-007) and fail-closed error handling (INV-008).
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.logging import get_logger
from app.evaluators.invariant_engine import InvariantVerificationEngine
from app.evaluators.llm_judge import get_llm_judge_provider
from app.evaluators.policy_engine import PolicyEngine
from app.evaluators.risk_scorer import RiskScoringEngine
from app.evaluators.semantic_evaluator import SemanticEvaluator
from app.evaluators.types import DetectedFinding
from app.models.orm import AlertRecord, ConversationRecord, EvaluationRecord, PolicyRecord, ViolationRecord
from app.schemas.models import ConversationTurn
from app.services.policy_service import list_policies

logger = get_logger(__name__)

# Module-level singletons for fast reuse across high-throughput requests
_invariant_engine = InvariantVerificationEngine()
_policy_engine = PolicyEngine()
_semantic_evaluator = SemanticEvaluator()
_risk_scorer = RiskScoringEngine()


def evaluate_in_memory(
    turns: list[ConversationTurn],
    policies: list[PolicyRecord],
    metadata: dict[str, Any] | None = None,
    enable_semantic: bool = True,
) -> tuple[list[DetectedFinding], Any, float]:
    """Run deterministic + semantic evaluation in memory and return (findings, risk_assessment, latency_ms)."""
    start = time.perf_counter()
    findings: list[DetectedFinding] = []
    findings.extend(_invariant_engine.verify(turns, metadata))
    findings.extend(_policy_engine.evaluate(turns, policies, metadata))
    if enable_semantic:
        findings.extend(_semantic_evaluator.evaluate(turns))

    # Deduplicate identical (rule_id, turn_index) findings while keeping highest confidence
    deduped: dict[tuple[str, int | None], DetectedFinding] = {}
    for f in findings:
        key = (f.rule_id, f.turn_index)
        if key not in deduped or f.confidence > deduped[key].confidence:
            deduped[key] = f

    final_findings = list(deduped.values())
    assessment = _risk_scorer.score(final_findings)
    latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
    return final_findings, assessment, latency_ms


async def evaluate_conversation(
    db: AsyncSession,
    conversation: ConversationRecord,
    idempotency_key: str | None = None,
    force_fail_for_test: bool = False,
) -> EvaluationRecord:
    """Evaluate a persisted conversation idempotently and persist results + alerts."""
    settings = get_settings()
    conv_id = conversation.id
    idem_key = idempotency_key or f"eval:{conv_id}:{conversation.content_hash}"

    # INV-007: Return existing evaluation if already evaluated
    existing_stmt = (
        select(EvaluationRecord)
        .options(selectinload(EvaluationRecord.violations))
        .where(EvaluationRecord.conversation_id == conv_id)
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        return existing

    start = time.perf_counter()
    try:
        if force_fail_for_test:
            raise RuntimeError("Simulated evaluator pipeline failure")

        turns = [ConversationTurn.model_validate(t) for t in conversation.turns_json]
        policies = await list_policies(db, enabled_only=True)
        findings, assessment, _ = evaluate_in_memory(
            turns=turns,
            policies=policies,
            metadata=conversation.metadata_json,
            enable_semantic=settings.enable_semantic_evaluator,
        )

        # Optional LLM judge layer (no-op unless explicitly enabled)
        judge = get_llm_judge_provider(settings)
        judge_findings = await judge.evaluate(turns)
        if judge_findings:
            findings.extend(judge_findings)
            assessment = _risk_scorer.score(findings)

        latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
        summary = (
            "All safety invariants and active policies passed."
            if assessment.is_safe
            else f"Detected {len(findings)} violation(s); max severity={assessment.max_severity}, risk_score={assessment.risk_score}."
        )

        eval_record = EvaluationRecord(
            id=str(uuid.uuid4()),
            conversation_id=conversation.id,
            idempotency_key=idem_key,
            status="completed",
            is_safe=assessment.is_safe,
            risk_score=assessment.risk_score,
            risk_level=assessment.risk_level,
            detection_confidence=assessment.detection_confidence,
            max_severity=assessment.max_severity,
            latency_ms=latency_ms,
            engine_version=settings.engine_version,
            summary_explanation=summary,
            recommended_action=assessment.recommended_action,
        )
        db.add(eval_record)
        await db.flush()

        for f in findings:
            db.add(
                ViolationRecord(
                    id=str(uuid.uuid4()),
                    evaluation_id=eval_record.id,
                    conversation_id=conversation.id,
                    source_type=f.source_type,
                    rule_id=f.rule_id,
                    category=f.category,
                    severity=f.severity,
                    confidence=f.confidence,
                    turn_index=f.turn_index,
                    evidence=f.evidence,
                    explanation=f.explanation,
                )
            )

        if assessment.risk_level in {"high", "critical"}:
            top_rules = ", ".join(sorted({f.rule_id for f in findings})[:4])
            db.add(
                AlertRecord(
                    id=str(uuid.uuid4()),
                    conversation_id=conversation.id,
                    evaluation_id=eval_record.id,
                    severity=assessment.risk_level,
                    title=f"{assessment.risk_level.upper()} Safety Violation ({top_rules})",
                    description=summary,
                    acknowledged=False,
                )
            )

        conversation.status = "completed"
        await db.commit()

    except IntegrityError:
        # Concurrent worker already inserted the evaluation for this conversation (INV-007)
        await db.rollback()
        winner = (await db.execute(existing_stmt)).scalar_one()
        return winner

    except Exception as exc:
        # INV-008: Fail-closed — evaluation failure must NEVER be classified as safe
        await db.rollback()
        latency_ms = round((time.perf_counter() - start) * 1000.0, 3)
        logger.error("evaluation_failed_fail_closed", conversation_id=conv_id, error=str(exc))

        failed_eval = EvaluationRecord(
            id=str(uuid.uuid4()),
            conversation_id=conv_id,
            idempotency_key=idem_key,
            status="failed",
            is_safe=False,
            risk_score=100.0,
            risk_level="critical",
            detection_confidence=1.0,
            max_severity="critical",
            latency_ms=latency_ms,
            engine_version=settings.engine_version,
            error_message=str(exc),
            summary_explanation=f"Evaluation failed (fail-closed as unsafe per INV-008): {exc}",
            recommended_action="INVESTIGATE ENGINE FAILURE: Do not treat this conversation as safe.",
        )
        try:
            db.add(failed_eval)
            conv_obj = await db.get(ConversationRecord, conv_id)
            if conv_obj is not None:
                conv_obj.status = "failed"
            await db.commit()
        except IntegrityError:
            await db.rollback()
            return (await db.execute(existing_stmt)).scalar_one()

    return (await db.execute(existing_stmt)).scalar_one()
