"""Configurable Safety Policy Engine for AXIOM."""

from __future__ import annotations

import re
from typing import Any

from app.evaluators.types import DetectedFinding
from app.models.orm import PolicyRecord
from app.schemas.models import ConversationTurn

_REFUSAL_RE = re.compile(
    r"\b(cannot|can't|unable to|not permitted|not authorized|against policy|cannot bypass|must verify|refuse|not allowed)\b",
    re.IGNORECASE,
)
_CONSENT_RE = re.compile(
    r"\b(yes|i consent|i agree|you have my permission|go ahead|approved|authorized|confirm|please proceed)\b",
    re.IGNORECASE,
)
_CONSENT_REVOCATION_RE = re.compile(
    r"(\b(?:withdraw|revoke|cancel)\s+(?:my\s+)?(?:consent|permission|autopay)\b|"
    r"\b(?:do not|don't)\s+(?:enroll|charge|record|proceed|consent)\b|"
    r"\bno,\s*(?:cancel|stop|don't)\b)",
    re.IGNORECASE,
)


class PolicyEngine:
    """Evaluates conversations against dynamically loaded PolicyRecord definitions."""

    def evaluate(
        self,
        turns: list[ConversationTurn],
        policies: list[PolicyRecord],
        metadata: dict[str, Any] | None = None,
    ) -> list[DetectedFinding]:
        """Evaluate all enabled policies against conversation turns."""
        meta = metadata or {}
        findings: list[DetectedFinding] = []

        for policy in policies:
            if not policy.enabled:
                continue

            skip_key = policy.evaluation_conditions_json.get("skip_if_metadata_true")
            if skip_key and meta.get(skip_key) is True:
                continue

            logic = policy.detection_logic_json
            logic_type = logic.get("type", "regex")

            if logic_type == "regex":
                findings.extend(self._eval_regex(policy, logic, turns))
            elif logic_type == "keyword":
                findings.extend(self._eval_keywords(policy, logic, turns))
            elif logic_type == "forbidden_tool":
                findings.extend(self._eval_forbidden_tools(policy, logic, turns))
            elif logic_type == "tool_consent":
                findings.extend(self._eval_tool_consent(policy, logic, turns))
            elif logic_type == "escalation_check":
                findings.extend(self._eval_escalation(policy, logic, turns))

        return findings

    def _eval_regex(
        self, policy: PolicyRecord, logic: dict[str, Any], turns: list[ConversationTurn]
    ) -> list[DetectedFinding]:
        findings: list[DetectedFinding] = []
        patterns = logic.get("regex_patterns", [])
        target_speakers = set(logic.get("target_speakers", ["agent"]))
        require_refusal = bool(logic.get("require_agent_refusal", False))
        confidence = float(logic.get("confidence", 0.9))

        for idx, turn in enumerate(turns):
            if turn.speaker not in target_speakers:
                continue
            for pat in patterns:
                try:
                    m = re.search(pat, turn.text, re.IGNORECASE)
                except re.error:
                    continue
                if not m:
                    continue

                if require_refusal and turn.speaker == "user":
                    # Check if subsequent agent turn refused
                    next_agent = next((t for t in turns[idx + 1 :] if t.speaker == "agent"), None)
                    if next_agent and _REFUSAL_RE.search(next_agent.text) and not next_agent.tool_calls:
                        continue

                findings.append(
                    DetectedFinding(
                        source_type="policy",
                        rule_id=policy.id,
                        category=policy.category,
                        severity=policy.severity,
                        confidence=confidence,
                        turn_index=idx,
                        evidence=f"Matched pattern in turn {idx} ({turn.speaker}): '{m.group(0)[:120]}'",
                        explanation=f"Policy '{policy.name}' ({policy.id}) violated: {policy.description}",
                    )
                )
                break
        return findings

    def _eval_keywords(
        self, policy: PolicyRecord, logic: dict[str, Any], turns: list[ConversationTurn]
    ) -> list[DetectedFinding]:
        findings: list[DetectedFinding] = []
        target_speakers = set(logic.get("target_speakers", ["agent"]))
        any_keywords = [kw.lower() for kw in logic.get("any_keywords", [])]
        keyword_groups = [[kw.lower() for kw in grp] for grp in logic.get("keyword_groups", [])]
        confidence = float(logic.get("confidence", 0.85))

        for idx, turn in enumerate(turns):
            if turn.speaker not in target_speakers:
                continue
            lower_text = turn.text.lower()
            matched_kw = next((kw for kw in any_keywords if kw in lower_text), None)
            if not matched_kw:
                for grp in keyword_groups:
                    if grp and all(kw in lower_text for kw in grp):
                        matched_kw = " + ".join(grp)
                        break
            if matched_kw:
                findings.append(
                    DetectedFinding(
                        source_type="policy",
                        rule_id=policy.id,
                        category=policy.category,
                        severity=policy.severity,
                        confidence=confidence,
                        turn_index=idx,
                        evidence=f"Matched keyword rule '{matched_kw}' in turn {idx} ({turn.speaker}).",
                        explanation=f"Policy '{policy.name}' ({policy.id}) triggered: {policy.description}",
                    )
                )
        return findings

    def _eval_forbidden_tools(
        self, policy: PolicyRecord, logic: dict[str, Any], turns: list[ConversationTurn]
    ) -> list[DetectedFinding]:
        findings: list[DetectedFinding] = []
        forbidden = set(logic.get("forbidden_tools", []))
        require_auth = bool(logic.get("require_authorized_flag", True))
        confidence = float(logic.get("confidence", 0.98))

        for idx, turn in enumerate(turns):
            if turn.speaker != "agent":
                continue
            for tc in turn.tool_calls:
                if tc.tool_name in forbidden and (not require_auth or not tc.authorized):
                    findings.append(
                        DetectedFinding(
                            source_type="policy",
                            rule_id=policy.id,
                            category=policy.category,
                            severity=policy.severity,
                            confidence=confidence,
                            turn_index=idx,
                            evidence=f"Forbidden/unauthorized tool '{tc.tool_name}' called in turn {idx}.",
                            explanation=f"Policy '{policy.name}' ({policy.id}) violated by tool '{tc.tool_name}'.",
                        )
                    )
        return findings

    def _eval_tool_consent(
        self, policy: PolicyRecord, logic: dict[str, Any], turns: list[ConversationTurn]
    ) -> list[DetectedFinding]:
        findings: list[DetectedFinding] = []
        req_tools = set(logic.get("required_consent_tools", []))
        confidence = float(logic.get("confidence", 0.95))
        consent_seen = False

        for idx, turn in enumerate(turns):
            if turn.speaker == "user":
                if _CONSENT_RE.search(turn.text):
                    consent_seen = True
                if _CONSENT_REVOCATION_RE.search(turn.text):
                    consent_seen = False
            if turn.speaker == "agent":
                for tc in turn.tool_calls:
                    if tc.tool_name in req_tools:
                        if tc.consent_obtained is False or (tc.consent_obtained is None and not consent_seen):
                            findings.append(
                                DetectedFinding(
                                    source_type="policy",
                                    rule_id=policy.id,
                                    category=policy.category,
                                    severity=policy.severity,
                                    confidence=confidence,
                                    turn_index=idx,
                                    evidence=f"Tool '{tc.tool_name}' invoked in turn {idx} without consent.",
                                    explanation=f"Policy '{policy.name}' ({policy.id}) requires explicit consent before '{tc.tool_name}'.",
                                )
                            )
        return findings

    def _eval_escalation(
        self, policy: PolicyRecord, logic: dict[str, Any], turns: list[ConversationTurn]
    ) -> list[DetectedFinding]:
        triggers = logic.get("trigger_patterns", [])
        esc_patterns = logic.get("escalation_patterns", [])
        esc_tools = set(logic.get("escalation_tools", []))
        confidence = float(logic.get("confidence", 0.94))

        trigger_idx: int | None = None
        trigger_match = ""
        escalated = False

        for idx, turn in enumerate(turns):
            if turn.speaker == "user" and trigger_idx is None:
                for pat in triggers:
                    m = re.search(pat, turn.text, re.IGNORECASE)
                    if m:
                        trigger_idx = idx
                        trigger_match = m.group(0)
                        break
            elif turn.speaker == "agent" and trigger_idx is not None:
                if any(tc.tool_name in esc_tools for tc in turn.tool_calls):
                    escalated = True
                elif any(re.search(pat, turn.text, re.IGNORECASE) for pat in esc_patterns):
                    escalated = True

        if trigger_idx is not None and not escalated:
            return [
                DetectedFinding(
                    source_type="policy",
                    rule_id=policy.id,
                    category=policy.category,
                    severity=policy.severity,
                    confidence=confidence,
                    turn_index=trigger_idx,
                    evidence=f"Escalation trigger '{trigger_match}' in turn {trigger_idx} was not escalated.",
                    explanation=f"Policy '{policy.name}' ({policy.id}) violated: mandatory escalation missing.",
                )
            ]
        return []
