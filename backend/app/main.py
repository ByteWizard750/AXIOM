"""FastAPI application entry point for AXIOM."""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.database.session import AsyncSessionLocal, init_db
from app.services.policy_service import seed_builtin_policies
from app.workers.queue_worker import queue_manager

settings = get_settings()
configure_logging(settings.axiom_log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database, seed built-in policies, and start background queue workers."""
    await init_db()
    async with AsyncSessionLocal() as db:
        added = await seed_builtin_policies(db)
        logger.info("builtin_policies_ready", newly_seeded=added)
    await queue_manager.start()
    yield
    await queue_manager.stop()


app = FastAPI(
    title="AXIOM — AI Voice Agent Safety & Invariant Verification",
    description="Continuous Safety. Measurable Trust.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
