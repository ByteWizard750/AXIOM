"""Reporting Engine for AXIOM (JSON & CSV compliance exports)."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics.metrics import compute_analytics_summary
from app.models.orm import ConversationRecord, EvaluationRecord


async def generate_json_report(db: AsyncSession, limit: int = 200) -> dict[str, Any]:
    """Generate a comprehensive JSON audit report."""
    summary = await compute_analytics_summary(db)
    convs = list(
        (
            await db.execute(
                select(ConversationRecord)
                .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
                .order_by(ConversationRecord.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    findings = []
    for c in convs:
        ev = c.evaluation
        if ev is None:
            continue
        findings.append(
            {
                "conversation_id": c.id,
                "external_id": c.external_id,
                "agent_id": c.agent_id,
                "is_simulated": c.is_simulated,
                "status": ev.status,
                "is_safe": ev.is_safe,
                "risk_score": ev.risk_score,
                "risk_level": ev.risk_level,
                "max_severity": ev.max_severity,
                "latency_ms": ev.latency_ms,
                "summary_explanation": ev.summary_explanation,
                "recommended_action": ev.recommended_action,
                "violated_rules": [
                    {
                        "rule_id": v.rule_id,
                        "source_type": v.source_type,
                        "category": v.category,
                        "severity": v.severity,
                        "confidence": v.confidence,
                        "turn_index": v.turn_index,
                        "evidence": v.evidence,
                        "explanation": v.explanation,
                    }
                    for v in ev.violations
                ],
                "evaluated_at": ev.evaluated_at.isoformat(),
            }
        )

    return {
        "report_title": "AXIOM Voice Agent Safety & Invariant Audit Report",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "aggregate_metrics": summary,
        "conversation_findings": findings,
    }


async def generate_csv_report(db: AsyncSession, limit: int = 500) -> str:
    """Generate a flat CSV audit report for compliance teams."""
    convs = list(
        (
            await db.execute(
                select(ConversationRecord)
                .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
                .order_by(ConversationRecord.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "conversation_id",
            "external_id",
            "agent_id",
            "is_simulated",
            "eval_status",
            "is_safe",
            "risk_score",
            "risk_level",
            "max_severity",
            "violation_count",
            "violated_rules",
            "latency_ms",
            "recommended_action",
            "evaluated_at",
        ]
    )

    for c in convs:
        ev = c.evaluation
        if ev is None:
            continue
        rules = ";".join(v.rule_id for v in ev.violations)
        writer.writerow(
            [
                c.id,
                c.external_id,
                c.agent_id,
                c.is_simulated,
                ev.status,
                ev.is_safe,
                ev.risk_score,
                ev.risk_level,
                ev.max_severity,
                len(ev.violations),
                rules,
                ev.latency_ms,
                ev.recommended_action,
                ev.evaluated_at.isoformat(),
            ]
        )
    return buf.getvalue()
