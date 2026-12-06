"""Seed AXIOM database with built-in policies and labelled synthetic conversations."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.database.session import AsyncSessionLocal, init_db
from app.schemas.models import ConversationIngestRequest
from app.services.ingestion_service import ingest_conversation
from app.services.policy_service import seed_builtin_policies


async def main() -> None:
    await init_db()
    dataset_path = ROOT / "data" / "synthetic" / "conversations_labelled.json"
    if not dataset_path.exists():
        raise FileNotFoundError(f"Synthetic dataset not found at {dataset_path}")

    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    async with AsyncSessionLocal() as db:
        await seed_builtin_policies(db)
        created = 0
        for item in records:
            req = ConversationIngestRequest.model_validate({**item, "evaluate_immediately": True})
            _, is_new = await ingest_conversation(db, req, evaluate_now=True)
            if is_new:
                created += 1
        print(f"Seeded {created} new conversations (total in dataset: {len(records)}).")


if __name__ == "__main__":
    asyncio.run(main())
