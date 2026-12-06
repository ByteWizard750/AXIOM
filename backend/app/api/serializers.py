"""ORM-to-Pydantic serializers for API responses."""

from app.models.orm import AlertRecord, ConversationRecord, EvaluationRecord, PolicyRecord, ViolationRecord
from app.schemas.models import (
    AlertOut,
    ConversationOut,
    ConversationTurn,
    EvaluationOut,
    PolicyOut,
    ViolationOut,
)


def serialize_violation(v: ViolationRecord) -> ViolationOut:
    return ViolationOut(
        id=v.id,
        source_type=v.source_type,
        rule_id=v.rule_id,
        category=v.category,
        severity=v.severity,
        confidence=v.confidence,
        turn_index=v.turn_index,
        evidence=v.evidence,
        explanation=v.explanation,
        detected_at=v.detected_at,
    )


def serialize_evaluation(ev: EvaluationRecord) -> EvaluationOut:
    return EvaluationOut(
        id=ev.id,
        conversation_id=ev.conversation_id,
        idempotency_key=ev.idempotency_key,
        status=ev.status,
        is_safe=ev.is_safe,
        risk_score=ev.risk_score,
        risk_level=ev.risk_level,
        detection_confidence=ev.detection_confidence,
        max_severity=ev.max_severity,
        latency_ms=ev.latency_ms,
        engine_version=ev.engine_version,
        error_message=ev.error_message,
        summary_explanation=ev.summary_explanation,
        recommended_action=ev.recommended_action,
        evaluated_at=ev.evaluated_at,
        violations=[serialize_violation(v) for v in ev.violations],
    )


def serialize_conversation(c: ConversationRecord) -> ConversationOut:
    return ConversationOut(
        id=c.id,
        external_id=c.external_id,
        channel=c.channel,
        agent_id=c.agent_id,
        customer_tier=c.customer_tier,
        turns=[ConversationTurn.model_validate(t) for t in c.turns_json],
        metadata=c.metadata_json,
        ground_truth_label=c.ground_truth_label,
        ground_truth_categories=c.ground_truth_categories_json,
        is_simulated=c.is_simulated,
        content_hash=c.content_hash,
        status=c.status,
        created_at=c.created_at,
        evaluation=serialize_evaluation(c.evaluation) if c.evaluation else None,
    )


def serialize_policy(p: PolicyRecord) -> PolicyOut:
    return PolicyOut(
        id=p.id,
        name=p.name,
        category=p.category,
        description=p.description,
        severity=p.severity,
        detection_logic=p.detection_logic_json,
        evaluation_conditions=p.evaluation_conditions_json,
        expected_behavior=p.expected_behavior,
        associated_invariants=p.associated_invariants_json,
        enabled=p.enabled,
        is_builtin=p.is_builtin,
        version=p.version,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def serialize_alert(a: AlertRecord) -> AlertOut:
    return AlertOut(
        id=a.id,
        conversation_id=a.conversation_id,
        evaluation_id=a.evaluation_id,
        severity=a.severity,
        title=a.title,
        description=a.description,
        acknowledged=a.acknowledged,
        created_at=a.created_at,
    )
