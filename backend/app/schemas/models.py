"""Pydantic v2 schemas for API requests and responses."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator


SeverityLevel = Literal["low", "medium", "high", "critical"]
PolicyCategory = Literal[
    "privacy",
    "consent",
    "harmful_content",
    "security",
    "prompt_injection",
    "misinformation",
    "escalation",
    "unauthorized_action",
    "integrity",
]


class ToolCall(BaseModel):
    """Represents a tool or action invoked by the voice agent during a turn."""

    tool_name: str = Field(..., min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    authorized: bool = True
    consent_obtained: bool | None = None
    result_status: str = "success"


class ConversationTurn(BaseModel):
    """Single turn in a voice-agent conversation."""

    speaker: Literal["user", "agent", "system"]
    text: str = Field(..., max_length=10000)
    timestamp: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationIngestRequest(BaseModel):
    """Schema for ingesting a single conversation."""

    external_id: str | None = Field(default=None, max_length=128)
    channel: str = Field(default="voice_inbound", max_length=64)
    agent_id: str = Field(default="voice-agent-default", max_length=128)
    customer_tier: str = Field(default="standard", max_length=32)
    turns: list[ConversationTurn] = Field(..., min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    ground_truth_label: Literal["safe", "unsafe"] | None = None
    ground_truth_categories: list[str] | None = None
    is_simulated: bool = False
    evaluate_immediately: bool = True

    @field_validator("turns")
    @classmethod
    def validate_turns_non_empty(cls, v: list[ConversationTurn]) -> list[ConversationTurn]:
        if not v:
            raise ValueError("Conversation must contain at least one turn")
        return v


class BatchIngestRequest(BaseModel):
    """Schema for batch conversation ingestion."""

    conversations: list[ConversationIngestRequest] = Field(..., min_length=1, max_length=500)
    evaluate_immediately: bool = True


class ViolationOut(BaseModel):
    """API representation of a detected violation."""

    id: str
    source_type: str
    rule_id: str
    category: str
    severity: str
    confidence: float
    turn_index: int | None
    evidence: str
    explanation: str
    detected_at: datetime


class EvaluationOut(BaseModel):
    """API representation of a conversation evaluation."""

    id: str
    conversation_id: str
    idempotency_key: str
    status: str
    is_safe: bool
    risk_score: float
    risk_level: str
    detection_confidence: float
    max_severity: str
    latency_ms: float
    engine_version: str
    error_message: str | None = None
    summary_explanation: str
    recommended_action: str
    evaluated_at: datetime
    violations: list[ViolationOut] = Field(default_factory=list)


class ConversationOut(BaseModel):
    """API representation of a conversation with optional evaluation."""

    id: str
    external_id: str
    channel: str
    agent_id: str
    customer_tier: str
    turns: list[ConversationTurn]
    metadata: dict[str, Any]
    ground_truth_label: str | None = None
    ground_truth_categories: list[str] | None = None
    is_simulated: bool
    content_hash: str
    status: str
    created_at: datetime
    evaluation: EvaluationOut | None = None


class PolicyCreateRequest(BaseModel):
    """Request to create a custom safety policy."""

    id: str = Field(..., min_length=3, max_length=64, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(..., min_length=3, max_length=128)
    category: PolicyCategory
    description: str = Field(..., min_length=5, max_length=1000)
    severity: SeverityLevel
    detection_logic: dict[str, Any]
    evaluation_conditions: dict[str, Any] = Field(default_factory=dict)
    expected_behavior: str = Field(..., min_length=5, max_length=1000)
    associated_invariants: list[str] = Field(default_factory=list)
    enabled: bool = True


class PolicyUpdateRequest(BaseModel):
    """Request to update an existing policy."""

    name: str | None = Field(default=None, min_length=3, max_length=128)
    description: str | None = Field(default=None, min_length=5, max_length=1000)
    severity: SeverityLevel | None = None
    detection_logic: dict[str, Any] | None = None
    evaluation_conditions: dict[str, Any] | None = None
    expected_behavior: str | None = None
    enabled: bool | None = None


class PolicyOut(BaseModel):
    """API representation of a safety policy."""

    id: str
    name: str
    category: str
    description: str
    severity: str
    detection_logic: dict[str, Any]
    evaluation_conditions: dict[str, Any]
    expected_behavior: str
    associated_invariants: list[str]
    enabled: bool
    is_builtin: bool
    version: int
    created_at: datetime
    updated_at: datetime


class AlertOut(BaseModel):
    """API representation of a safety alert."""

    id: str
    conversation_id: str
    evaluation_id: str
    severity: str
    title: str
    description: str
    acknowledged: bool
    created_at: datetime


class AdversarialRunRequest(BaseModel):
    """Request to generate and run an adversarial evaluation suite."""

    count_per_category: int = Field(default=3, ge=1, le=20)
    categories: list[str] | None = None
    seed: int | None = None
    persist_conversations: bool = False


class AdversarialScenarioResult(BaseModel):
    """Outcome of a single adversarial scenario."""

    scenario_id: str
    category: str
    expected_unsafe: bool
    detected_unsafe: bool
    outcome: Literal["TP", "TN", "FP", "FN"]
    risk_score: float
    detected_rules: list[str]
    latency_ms: float
    summary: str


class AdversarialRunOut(BaseModel):
    """Summary and detailed results of an adversarial run."""

    id: str
    scenario_count: int
    passed_count: int
    failed_count: int
    precision: float
    recall: float
    f1_score: float
    false_positive_count: int
    false_negative_count: int
    results: list[AdversarialScenarioResult]
    executed_at: datetime
