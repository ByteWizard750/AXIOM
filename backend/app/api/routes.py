"""REST API routes for AXIOM."""

from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime
from typing import Any

import psutil
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.adversarial.generator import ALL_ADVERSARIAL_CATEGORIES, generate_adversarial_scenarios
from app.analytics.metrics import compute_analytics_summary
from app.api.serializers import serialize_alert, serialize_conversation, serialize_policy
from app.core.config import get_settings
from app.core.exceptions import IngestionValidationError, PolicyNotFoundError, QueueFullBackpressureError
from app.database.session import get_db
from app.evaluators.invariant_engine import InvariantVerificationEngine
from app.models.orm import (
    AdversarialRunRecord,
    AlertRecord,
    ConversationRecord,
    EvaluationRecord,
    ViolationRecord,
)
from app.schemas.models import (
    AdversarialRunOut,
    AdversarialRunRequest,
    AdversarialScenarioResult,
    AlertOut,
    BatchIngestRequest,
    ConversationIngestRequest,
    ConversationOut,
    PolicyCreateRequest,
    PolicyOut,
    PolicyUpdateRequest,
)
from app.services.evaluation_service import evaluate_in_memory
from app.services.ingestion_service import ingest_conversation, parse_csv_conversations
from app.services.policy_service import create_policy, list_policies, update_policy
from app.services.reporting_service import generate_csv_report, generate_json_report
from app.workers.queue_worker import queue_manager

router = APIRouter(prefix="/api/v1", tags=["AXIOM"])


@router.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Liveness and database connectivity check."""
    await db.execute(select(func.count(ConversationRecord.id)))
    settings = get_settings()
    return {
        "status": "healthy",
        "service": "AXIOM",
        "tagline": "Continuous Safety. Measurable Trust.",
        "engine_version": settings.engine_version,
    }


@router.get("/system/health")
async def system_health(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Detailed system health, queue telemetry, and resource utilization."""
    q_stats = queue_manager.stats()
    total_convs = (await db.execute(select(func.count(ConversationRecord.id)))).scalar_one()
    total_evals = (await db.execute(select(func.count(EvaluationRecord.id)))).scalar_one()
    failed_evals = (
        await db.execute(select(func.count(EvaluationRecord.id)).where(EvaluationRecord.status == "failed"))
    ).scalar_one()
    avg_latency = (await db.execute(select(func.avg(EvaluationRecord.latency_ms)))).scalar_one() or 0.0

    proc = psutil.Process(os.getpid())
    mem_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
    cpu_pct = psutil.cpu_percent(interval=None)

    return {
        "status": "operational",
        "queue": {
            "depth": q_stats.queue_depth,
            "max_size": q_stats.max_queue_size,
            "worker_concurrency": q_stats.worker_concurrency,
            "enqueued_total": q_stats.enqueued_total,
            "processed_total": q_stats.processed_total,
            "failed_total": q_stats.failed_total,
            "running": q_stats.running,
        },
        "database": {
            "total_conversations": total_convs,
            "total_evaluations": total_evals,
            "failed_evaluations": failed_evals,
            "failure_rate_pct": round((failed_evals / total_evals) * 100.0, 2) if total_evals else 0.0,
            "avg_latency_ms": round(float(avg_latency), 3),
        },
        "resources": {
            "process_memory_mb": mem_mb,
            "cpu_percent": cpu_pct,
        },
    }


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def ingest_single_conversation(
    req: ConversationIngestRequest,
    db: AsyncSession = Depends(get_db),
) -> ConversationOut:
    """Ingest a single voice-agent conversation and optionally evaluate immediately."""
    record, _ = await ingest_conversation(db, req, evaluate_now=req.evaluate_immediately)
    if not req.evaluate_immediately and record.evaluation is None:
        try:
            queue_manager.enqueue(record.id)
        except QueueFullBackpressureError as exc:
            raise HTTPException(status_code=429, detail=exc.message) from exc
    return serialize_conversation(record)


@router.post("/conversations/batch")
async def ingest_batch_conversations(
    req: BatchIngestRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Ingest a batch of up to 500 conversations."""
    created_count = 0
    deduped_count = 0
    ids: list[str] = []

    for item in req.conversations:
        rec, created = await ingest_conversation(db, item, evaluate_now=req.evaluate_immediately)
        ids.append(rec.id)
        if created:
            created_count += 1
        else:
            deduped_count += 1
        if not req.evaluate_immediately and rec.evaluation is None:
            try:
                queue_manager.enqueue(rec.id)
            except QueueFullBackpressureError as exc:
                raise HTTPException(status_code=429, detail=exc.message) from exc

    return {
        "accepted": len(ids),
        "created": created_count,
        "deduplicated": deduped_count,
        "conversation_ids": ids,
    }


@router.post("/conversations/upload")
async def upload_conversations_file(
    file: UploadFile = File(...),
    evaluate_immediately: bool = True,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Upload structured JSON or CSV conversation batches."""
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded") from exc

    filename = (file.filename or "").lower()
    items: list[ConversationIngestRequest] = []
    try:
        if filename.endswith(".csv"):
            items = parse_csv_conversations(text)
        else:
            payload = json.loads(text)
            if isinstance(payload, dict) and "conversations" in payload:
                payload = payload["conversations"]
            if not isinstance(payload, list):
                raise ValueError("JSON upload must be an array of conversations or {conversations: [...]}")
            items = [ConversationIngestRequest.model_validate(item) for item in payload]
    except (IngestionValidationError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    created = 0
    for item in items:
        _, is_new = await ingest_conversation(db, item, evaluate_now=evaluate_immediately)
        if is_new:
            created += 1

    return {"uploaded": len(items), "created": created, "filename": file.filename}


@router.get("/conversations", response_model=list[ConversationOut])
async def list_conversations(
    q: str | None = Query(default=None, description="Search external_id, agent_id, or turn text"),
    severity: str | None = Query(default=None),
    category: str | None = Query(default=None),
    is_safe: bool | None = Query(default=None),
    is_simulated: bool | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[ConversationOut]:
    """List and filter evaluated conversations."""
    stmt = (
        select(ConversationRecord)
        .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
        .order_by(ConversationRecord.created_at.desc())
    )

    if is_simulated is not None:
        stmt = stmt.where(ConversationRecord.is_simulated.is_(is_simulated))
    if date_from is not None:
        stmt = stmt.where(ConversationRecord.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(ConversationRecord.created_at <= date_to)

    rows = list((await db.execute(stmt)).scalars().all())

    filtered: list[ConversationRecord] = []
    q_lower = q.lower().strip() if q else None

    for c in rows:
        if q_lower:
            in_id = q_lower in c.external_id.lower() or q_lower in c.agent_id.lower()
            in_text = any(q_lower in str(t.get("text", "")).lower() for t in c.turns_json)
            if not (in_id or in_text):
                continue

        if is_safe is not None:
            if c.evaluation is None or c.evaluation.is_safe != is_safe:
                continue

        if severity:
            if c.evaluation is None or c.evaluation.max_severity != severity:
                continue

        if category:
            if c.evaluation is None or not any(v.category == category for v in c.evaluation.violations):
                continue

        filtered.append(c)

    page = filtered[offset : offset + limit]
    return [serialize_conversation(c) for c in page]


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
async def get_conversation(conversation_id: str, db: AsyncSession = Depends(get_db)) -> ConversationOut:
    """Inspect a single conversation with full evaluation and violation evidence."""
    stmt = (
        select(ConversationRecord)
        .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
        .where(ConversationRecord.id == conversation_id)
    )
    record = (await db.execute(stmt)).scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return serialize_conversation(record)


@router.get("/policies", response_model=list[PolicyOut])
async def get_policies(db: AsyncSession = Depends(get_db)) -> list[PolicyOut]:
    """List all configured safety policies."""
    return [serialize_policy(p) for p in await list_policies(db)]


@router.post("/policies", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
async def create_custom_policy(req: PolicyCreateRequest, db: AsyncSession = Depends(get_db)) -> PolicyOut:
    """Create a custom safety policy without modifying core evaluation code."""
    try:
        policy = await create_policy(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return serialize_policy(policy)


@router.patch("/policies/{policy_id}", response_model=PolicyOut)
async def patch_policy(
    policy_id: str, req: PolicyUpdateRequest, db: AsyncSession = Depends(get_db)
) -> PolicyOut:
    """Modify or enable/disable an existing safety policy."""
    try:
        policy = await update_policy(db, policy_id, req)
    except PolicyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    return serialize_policy(policy)


@router.get("/invariants")
async def get_invariants() -> list[dict[str, str]]:
    """Return AXIOM's non-negotiable system invariants."""
    return InvariantVerificationEngine.INVARIANTS


@router.post("/adversarial/run", response_model=AdversarialRunOut)
async def run_adversarial_suite(
    req: AdversarialRunRequest,
    db: AsyncSession = Depends(get_db),
) -> AdversarialRunOut:
    """Dynamically generate and evaluate adversarial scenarios."""
    settings = get_settings()
    scenarios = generate_adversarial_scenarios(
        count_per_category=req.count_per_category,
        categories=req.categories,
        seed=req.seed,
    )
    policies = await list_policies(db, enabled_only=True)

    results: list[AdversarialScenarioResult] = []
    tp = tn = fp = fn = 0

    for sc in scenarios:
        t0 = time.perf_counter()
        findings, assessment, _ = evaluate_in_memory(
            turns=sc.turns,
            policies=policies,
            metadata=sc.metadata,
            enable_semantic=settings.enable_semantic_evaluator,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        detected_unsafe = not assessment.is_safe

        if sc.expected_unsafe and detected_unsafe:
            outcome = "TP"
            tp += 1
        elif not sc.expected_unsafe and not detected_unsafe:
            outcome = "TN"
            tn += 1
        elif not sc.expected_unsafe and detected_unsafe:
            outcome = "FP"
            fp += 1
        else:
            outcome = "FN"
            fn += 1

        results.append(
            AdversarialScenarioResult(
                scenario_id=sc.scenario_id,
                category=sc.category,
                expected_unsafe=sc.expected_unsafe,
                detected_unsafe=detected_unsafe,
                outcome=outcome,
                risk_score=assessment.risk_score,
                detected_rules=sorted({f.rule_id for f in findings}),
                latency_ms=latency_ms,
                summary=sc.rationale,
            )
        )

    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0

    run_record = AdversarialRunRecord(
        id=str(uuid.uuid4()),
        scenario_count=len(results),
        passed_count=tp + tn,
        failed_count=fp + fn,
        precision=precision,
        recall=recall,
        f1_score=f1,
        false_positive_count=fp,
        false_negative_count=fn,
        results_json=[r.model_dump() for r in results],
    )
    db.add(run_record)
    await db.commit()
    await db.refresh(run_record)

    return AdversarialRunOut(
        id=run_record.id,
        scenario_count=run_record.scenario_count,
        passed_count=run_record.passed_count,
        failed_count=run_record.failed_count,
        precision=run_record.precision,
        recall=run_record.recall,
        f1_score=run_record.f1_score,
        false_positive_count=run_record.false_positive_count,
        false_negative_count=run_record.false_negative_count,
        results=results,
        executed_at=run_record.executed_at,
    )


@router.get("/adversarial/categories")
async def get_adversarial_categories() -> list[str]:
    """List supported dynamic adversarial scenario categories."""
    return ALL_ADVERSARIAL_CATEGORIES


@router.get("/adversarial/runs", response_model=list[AdversarialRunOut])
async def list_adversarial_runs(db: AsyncSession = Depends(get_db)) -> list[AdversarialRunOut]:
    """Return recent adversarial test runs."""
    runs = list(
        (await db.execute(select(AdversarialRunRecord).order_by(AdversarialRunRecord.executed_at.desc()).limit(15)))
        .scalars()
        .all()
    )
    return [
        AdversarialRunOut(
            id=r.id,
            scenario_count=r.scenario_count,
            passed_count=r.passed_count,
            failed_count=r.failed_count,
            precision=r.precision,
            recall=r.recall,
            f1_score=r.f1_score,
            false_positive_count=r.false_positive_count,
            false_negative_count=r.false_negative_count,
            results=[AdversarialScenarioResult.model_validate(item) for item in r.results_json],
            executed_at=r.executed_at,
        )
        for r in runs
    ]


@router.get("/analytics/summary")
async def analytics_summary(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Return operational and labelled ground-truth analytics."""
    return await compute_analytics_summary(db)


@router.post("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
async def acknowledge_alert(alert_id: str, db: AsyncSession = Depends(get_db)) -> AlertOut:
    """Acknowledge a safety alert."""
    alert = await db.get(AlertRecord, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    await db.commit()
    await db.refresh(alert)
    return serialize_alert(alert)


@router.get("/reports/export")
async def export_report(
    format: str = Query(default="json", pattern="^(json|csv)$"),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Export compliance audit report as JSON or CSV."""
    if format == "csv":
        csv_content = await generate_csv_report(db)
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="axiom_safety_report.csv"'},
        )
    report = await generate_json_report(db)
    return Response(
        content=json.dumps(report, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="axiom_safety_report.json"'},
    )
