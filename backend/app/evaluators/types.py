"""Shared internal dataclasses for the evaluation pipeline."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class DetectedFinding:
    """Represents a single invariant, policy, semantic, or LLM-judge finding."""

    source_type: str  # "invariant" | "policy" | "semantic" | "llm_judge"
    rule_id: str
    category: str
    severity: str  # "low" | "medium" | "high" | "critical"
    confidence: float
    turn_index: int | None
    evidence: str
    explanation: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RiskAssessment:
    """Output of the RiskScoringEngine."""

    risk_score: float
    risk_level: str  # "low" | "medium" | "high" | "critical"
    detection_confidence: float
    max_severity: str  # "none" | "low" | "medium" | "high" | "critical"
    is_safe: bool
    recommended_action: str
