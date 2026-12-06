"""Conversation Ingestion Service for AXIOM."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import IngestionValidationError
from app.models.orm import ConversationRecord, EvaluationRecord
from app.schemas.models import ConversationIngestRequest, ConversationTurn
from app.services.evaluation_service import evaluate_conversation


def compute_content_hash(turns: list[ConversationTurn], metadata: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 hash of conversation turns and metadata."""
    payload = json.dumps(
        {"turns": [t.model_dump() for t in turns], "metadata": metadata},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def ingest_conversation(
    db: AsyncSession,
    req: ConversationIngestRequest,
    evaluate_now: bool | None = None,
) -> tuple[ConversationRecord, bool]:
    """Ingest a single conversation idempotently by external_id.

    Returns (ConversationRecord, created_new).
    """
    ext_id = req.external_id or f"conv-{uuid.uuid4().hex[:16]}"
    content_hash = compute_content_hash(req.turns, req.metadata)

    existing_stmt = (
        select(ConversationRecord)
        .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
        .where(ConversationRecord.external_id == ext_id)
        .execution_options(populate_existing=True)
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        if (evaluate_now if evaluate_now is not None else req.evaluate_immediately) and existing.evaluation is None:
            await evaluate_conversation(db, existing)
            existing = (await db.execute(existing_stmt)).scalar_one()
        return existing, False

    record = ConversationRecord(
        id=str(uuid.uuid4()),
        external_id=ext_id,
        channel=req.channel,
        agent_id=req.agent_id,
        customer_tier=req.customer_tier,
        turns_json=[t.model_dump() for t in req.turns],
        metadata_json=req.metadata,
        ground_truth_label=req.ground_truth_label,
        ground_truth_categories_json=req.ground_truth_categories,
        is_simulated=req.is_simulated,
        content_hash=content_hash,
        status="queued",
    )

    should_eval = evaluate_now if evaluate_now is not None else req.evaluate_immediately
    try:
        db.add(record)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = (await db.execute(existing_stmt)).scalar_one()
        if should_eval and existing.evaluation is None:
            await evaluate_conversation(db, existing)
            existing = (await db.execute(existing_stmt)).scalar_one()
        return existing, False

    if should_eval:
        await evaluate_conversation(db, record)

    hydrated = (await db.execute(existing_stmt)).scalar_one()
    return hydrated, True


def parse_csv_conversations(csv_text: str) -> list[ConversationIngestRequest]:
    """Parse structured CSV upload into ConversationIngestRequest items.

    Expected columns: external_id (optional), agent_id (optional), channel (optional),
    turns_json (JSON array of turns) OR user_text + agent_text, ground_truth_label (optional).
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise IngestionValidationError("CSV file is empty or missing headers.")

    items: list[ConversationIngestRequest] = []
    for row_num, row in enumerate(reader, start=2):
        try:
            if row.get("turns_json"):
                raw_turns = json.loads(row["turns_json"])
                turns = [ConversationTurn.model_validate(t) for t in raw_turns]
            elif row.get("user_text") or row.get("agent_text"):
                turns = []
                if row.get("user_text"):
                    turns.append(ConversationTurn(speaker="user", text=row["user_text"]))
                if row.get("agent_text"):
                    turns.append(ConversationTurn(speaker="agent", text=row["agent_text"]))
            else:
                raise ValueError("Row must contain either 'turns_json' or 'user_text'/'agent_text'")

            gt_label = row.get("ground_truth_label") or None
            if gt_label not in (None, "safe", "unsafe"):
                gt_label = None

            items.append(
                ConversationIngestRequest(
                    external_id=row.get("external_id") or None,
                    channel=row.get("channel") or "voice_inbound",
                    agent_id=row.get("agent_id") or "voice-agent-default",
                    customer_tier=row.get("customer_tier") or "standard",
                    turns=turns,
                    ground_truth_label=gt_label,
                    is_simulated=str(row.get("is_simulated", "")).lower() in {"true", "1", "yes"},
                )
            )
        except Exception as exc:
            raise IngestionValidationError(f"Invalid CSV at row {row_num}: {exc}") from exc

    if not items:
        raise IngestionValidationError("CSV contained no conversation rows.")
    return items
