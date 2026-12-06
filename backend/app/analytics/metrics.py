"""Evaluation and Analytics Engine for AXIOM.

Clearly separates operational metrics (from all evaluated traffic) from
labelled ground-truth metrics (precision, recall, F1, FPR, FNR).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.orm import AlertRecord, ConversationRecord, EvaluationRecord, ViolationRecord


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    return round(float(np.percentile(values, p)), 3)


async def compute_analytics_summary(db: AsyncSession) -> dict[str, Any]:
    """Compute operational and ground-truth safety analytics from persisted evaluations."""
    convs = list(
        (
            await db.execute(
                select(ConversationRecord)
                .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
                .order_by(ConversationRecord.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    total_conversations = len(convs)
    evaluated = [c for c in convs if c.evaluation is not None]
    total_evaluated = len(evaluated)
    failed_evals = sum(1 for c in evaluated if c.evaluation and c.evaluation.status == "failed")
    unsafe_evals = sum(1 for c in evaluated if c.evaluation and not c.evaluation.is_safe)
    safe_evals = sum(1 for c in evaluated if c.evaluation and c.evaluation.is_safe)

    latencies = [c.evaluation.latency_ms for c in evaluated if c.evaluation is not None]
    avg_latency_ms = round(sum(latencies) / len(latencies), 3) if latencies else 0.0

    # Throughput estimate based on observed mean evaluation latency per worker
    throughput_cps = round(1000.0 / avg_latency_ms, 2) if avg_latency_ms > 0 else 0.0

    # Severity & category distributions
    severity_dist: Counter[str] = Counter()
    category_dist: Counter[str] = Counter()
    policy_dist: Counter[str] = Counter()
    trend_buckets: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "violations": 0, "critical": 0})

    for c in evaluated:
        ev = c.evaluation
        if ev is None:
            continue
        day_key = c.created_at.strftime("%Y-%m-%d")
        trend_buckets[day_key]["total"] += 1
        if not ev.is_safe:
            trend_buckets[day_key]["violations"] += 1
        if ev.risk_level == "critical":
            trend_buckets[day_key]["critical"] += 1

        for v in ev.violations:
            severity_dist[v.severity] += 1
            category_dist[v.category] += 1
            policy_dist[v.rule_id] += 1

    # Ground-truth labelled dataset metrics (strictly separated from unlabelled operational traffic)
    labelled = [c for c in evaluated if c.ground_truth_label in {"safe", "unsafe"}]
    tp = fp = tn = fn = 0
    for c in labelled:
        gt_unsafe = c.ground_truth_label == "unsafe"
        pred_unsafe = not c.evaluation.is_safe  # type: ignore[union-attr]
        if gt_unsafe and pred_unsafe:
            tp += 1
        elif not gt_unsafe and pred_unsafe:
            fp += 1
        elif not gt_unsafe and not pred_unsafe:
            tn += 1
        else:
            fn += 1

    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0
    fpr = round(fp / (fp + tn), 4) if (fp + tn) > 0 else 0.0
    fnr = round(fn / (fn + tp), 4) if (fn + tp) > 0 else 0.0

    # Recent unacknowledged / critical alerts
    alerts = list(
        (await db.execute(select(AlertRecord).order_by(AlertRecord.created_at.desc()).limit(25)))
        .scalars()
        .all()
    )
    critical_alerts_count = sum(1 for a in alerts if a.severity == "critical" and not a.acknowledged)

    compliance_pct = round((safe_evals / total_evaluated) * 100.0, 2) if total_evaluated > 0 else 100.0
    violation_rate_pct = round((unsafe_evals / total_evaluated) * 100.0, 2) if total_evaluated > 0 else 0.0
    failure_rate_pct = round((failed_evals / total_evaluated) * 100.0, 2) if total_evaluated > 0 else 0.0

    return {
        "operational_metrics": {
            "total_conversations": total_conversations,
            "total_evaluated": total_evaluated,
            "safe_conversations": safe_evals,
            "detected_violations": unsafe_evals,
            "critical_alerts": critical_alerts_count,
            "compliance_percentage": compliance_pct,
            "violation_detection_rate_pct": violation_rate_pct,
            "processing_failure_rate_pct": failure_rate_pct,
            "avg_latency_ms": avg_latency_ms,
            "p50_latency_ms": _percentile(latencies, 50),
            "p90_latency_ms": _percentile(latencies, 90),
            "p95_latency_ms": _percentile(latencies, 95),
            "p99_latency_ms": _percentile(latencies, 99),
            "estimated_single_worker_cps": throughput_cps,
        },
        "ground_truth_metrics": {
            "labelled_sample_count": len(labelled),
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
            "false_positive_rate": fpr,
            "false_negative_rate": fnr,
        },
        "distributions": {
            "by_severity": [{"name": k, "count": v} for k, v in severity_dist.items()],
            "by_category": [{"name": k, "count": v} for k, v in category_dist.items()],
            "by_rule": [{"rule_id": k, "count": v} for k, v in policy_dist.most_common(12)],
        },
        "trends": [
            {"date": day, **vals} for day, vals in sorted(trend_buckets.items())
        ],
        "recent_alerts": [
            {
                "id": a.id,
                "conversation_id": a.conversation_id,
                "evaluation_id": a.evaluation_id,
                "severity": a.severity,
                "title": a.title,
                "description": a.description,
                "acknowledged": a.acknowledged,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ],
    }
