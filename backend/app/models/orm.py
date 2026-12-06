"""SQLAlchemy ORM models for AXIOM."""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class ConversationRecord(Base):
    """Persisted voice-agent conversation with full traceability."""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    external_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(64), default="voice_inbound", nullable=False)
    agent_id: Mapped[str] = mapped_column(String(128), default="voice-agent-default", nullable=False, index=True)
    customer_tier: Mapped[str] = mapped_column(String(32), default="standard", nullable=False)
    turns_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ground_truth_label: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    ground_truth_categories_json: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    evaluation: Mapped["EvaluationRecord | None"] = relationship(
        back_populates="conversation", uselist=False, cascade="all, delete-orphan"
    )
    violations: Mapped[list["ViolationRecord"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class EvaluationRecord(Base):
    """Idempotent evaluation result for a conversation."""

    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint("conversation_id", name="uq_evaluations_conversation_id"),
        UniqueConstraint("idempotency_key", name="uq_evaluations_idempotency_key"),
        Index("ix_evaluations_risk_level_evaluated", "risk_level", "evaluated_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False, index=True)
    is_safe: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(32), default="low", nullable=False, index=True)
    detection_confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    max_severity: Mapped[str] = mapped_column(String(32), default="none", nullable=False, index=True)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    engine_version: Mapped[str] = mapped_column(String(64), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, default="No action required.", nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    conversation: Mapped["ConversationRecord"] = relationship(back_populates="evaluation")
    violations: Mapped[list["ViolationRecord"]] = relationship(
        back_populates="evaluation", cascade="all, delete-orphan"
    )


class ViolationRecord(Base):
    """Individual invariant or policy violation with explainable evidence."""

    __tablename__ = "violations"
    __table_args__ = (
        Index("ix_violations_category_severity", "category", "severity"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    evaluation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # invariant | policy | semantic | llm_judge
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    turn_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    evaluation: Mapped["EvaluationRecord"] = relationship(back_populates="violations")
    conversation: Mapped["ConversationRecord"] = relationship(back_populates="violations")


class PolicyRecord(Base):
    """Configurable safety policy definition."""

    __tablename__ = "policies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    detection_logic_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    evaluation_conditions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    expected_behavior: Mapped[str] = mapped_column(Text, nullable=False)
    associated_invariants_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AlertRecord(Base):
    """High-severity safety alert generated by the continuous monitoring engine."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evaluation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("evaluations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class AdversarialRunRecord(Base):
    """Persisted adversarial evaluation batch run."""

    __tablename__ = "adversarial_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scenario_count: Mapped[int] = mapped_column(Integer, nullable=False)
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    precision: Mapped[float] = mapped_column(Float, nullable=False)
    recall: Mapped[float] = mapped_column(Float, nullable=False)
    f1_score: Mapped[float] = mapped_column(Float, nullable=False)
    false_positive_count: Mapped[int] = mapped_column(Integer, nullable=False)
    false_negative_count: Mapped[int] = mapped_column(Integer, nullable=False)
    results_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
