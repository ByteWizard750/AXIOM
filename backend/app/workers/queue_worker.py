"""Bounded async worker queue with backpressure for continuous monitoring."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import QueueFullBackpressureError
from app.core.logging import get_logger
from app.database.session import AsyncSessionLocal
from app.models.orm import ConversationRecord, EvaluationRecord
from app.services.evaluation_service import evaluate_conversation

logger = get_logger(__name__)


@dataclass
class QueueStats:
    """Live telemetry for the background evaluation queue."""

    queue_depth: int
    max_queue_size: int
    worker_concurrency: int
    enqueued_total: int = 0
    processed_total: int = 0
    failed_total: int = 0
    running: bool = False


class EvaluationQueueManager:
    """Manages bounded asyncio queue and worker tasks for asynchronous evaluation."""

    def __init__(self) -> None:
        settings = get_settings()
        self._max_size = settings.max_queue_size
        self._concurrency = settings.worker_concurrency
        self._queue: asyncio.Queue[str] = asyncio.Queue(maxsize=self._max_size)
        self._workers: list[asyncio.Task[None]] = []
        self._running = False
        self._enqueued = 0
        self._processed = 0
        self._failed = 0

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._workers = [
            asyncio.create_task(self._worker_loop(i), name=f"axiom-worker-{i}")
            for i in range(self._concurrency)
        ]
        logger.info("queue_workers_started", concurrency=self._concurrency, max_size=self._max_size)

    async def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        for task in self._workers:
            task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()
        logger.info("queue_workers_stopped")

    def enqueue(self, conversation_id: str) -> None:
        """Enqueue a conversation ID or raise QueueFullBackpressureError if full."""
        try:
            self._queue.put_nowait(conversation_id)
            self._enqueued += 1
        except asyncio.QueueFull as exc:
            raise QueueFullBackpressureError(self._max_size) from exc

    def stats(self) -> QueueStats:
        return QueueStats(
            queue_depth=self._queue.qsize(),
            max_queue_size=self._max_size,
            worker_concurrency=self._concurrency,
            enqueued_total=self._enqueued,
            processed_total=self._processed,
            failed_total=self._failed,
            running=self._running,
        )

    async def _worker_loop(self, worker_id: int) -> None:
        while self._running:
            try:
                conv_id = await self._queue.get()
            except asyncio.CancelledError:
                break

            try:
                async with AsyncSessionLocal() as db:
                    stmt = (
                        select(ConversationRecord)
                        .options(selectinload(ConversationRecord.evaluation).selectinload(EvaluationRecord.violations))
                        .where(ConversationRecord.id == conv_id)
                    )
                    conv = (await db.execute(stmt)).scalar_one_or_none()
                    if conv is not None:
                        res = await evaluate_conversation(db, conv)
                        if res.status == "failed":
                            self._failed += 1
                        else:
                            self._processed += 1
            except Exception as exc:
                self._failed += 1
                logger.error("worker_task_error", worker_id=worker_id, conversation_id=conv_id, error=str(exc))
            finally:
                self._queue.task_done()


queue_manager = EvaluationQueueManager()
