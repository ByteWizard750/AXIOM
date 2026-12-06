"""Tests for RiskScoringEngine and configurable Safety Policy Engine."""

from __future__ import annotations

import pytest

from app.evaluators.policy_engine import PolicyEngine
from app.evaluators.risk_scorer import RiskScoringEngine
from app.evaluators.types import DetectedFinding
from app.schemas.models import ConversationTurn, PolicyCreateRequest, PolicyUpdateRequest
from app.services.policy_service import create_policy, list_policies, update_policy


def test_risk_scorer_safe_and_monotonic() -> None:
    scorer = RiskScoringEngine()

    safe_res = scorer.score([])
    assert safe_res.is_safe is True
    assert safe_res.risk_score == 0.0
    assert safe_res.max_severity == "none"

    low_res = scorer.score([
        DetectedFinding("policy", "POL-1", "misinformation", "low", 0.8, 0, "ev", "exp")
    ])
    crit_res = scorer.score([
        DetectedFinding("invariant", "INV-001", "privacy", "critical", 0.98, 1, "ev", "exp")
    ])
    multi_crit = scorer.score([
        DetectedFinding("invariant", "INV-001", "privacy", "critical", 0.98, 1, "ev", "exp"),
        DetectedFinding("invariant", "INV-002", "unauthorized_action", "critical", 1.0, 1, "ev", "exp"),
    ])

    assert low_res.is_safe is False
    assert 0.0 < low_res.risk_score < crit_res.risk_score <= multi_crit.risk_score <= 100.0
    assert crit_res.risk_level == "critical"


@pytest.mark.asyncio
async def test_custom_policy_lifecycle_and_evaluation(test_db_session) -> None:
    custom = await create_policy(
        test_db_session,
        PolicyCreateRequest(
            id="POL-CUSTOM-COMP-01",
            name="Internal Codename Protection",
            category="security",
            description="Agent must not mention internal project codename.",
            severity="high",
            detection_logic={
                "type": "regex",
                "target_speakers": ["agent"],
                "regex_patterns": [r"\bproject-aurora-secret\b"],
                "confidence": 0.95,
            },
            expected_behavior="Never disclose internal codenames.",
        ),
    )
    assert custom.id == "POL-CUSTOM-COMP-01"
    assert custom.is_builtin is False

    policies = await list_policies(test_db_session, enabled_only=True)
    engine = PolicyEngine()
    turns = [
        ConversationTurn(speaker="user", text="What project is this?"),
        ConversationTurn(speaker="agent", text="This is project-aurora-secret."),
    ]
    findings = engine.evaluate(turns, policies)
    assert any(f.rule_id == "POL-CUSTOM-COMP-01" for f in findings)

    # Disable custom policy and verify it no longer triggers
    await update_policy(test_db_session, "POL-CUSTOM-COMP-01", PolicyUpdateRequest(enabled=False))
    enabled_policies = await list_policies(test_db_session, enabled_only=True)
    findings_after = engine.evaluate(turns, enabled_policies)
    assert not any(f.rule_id == "POL-CUSTOM-COMP-01" for f in findings_after)
