"""Pytest fixtures for isolated async database and FastAPI test client."""

from __future__ import annotations

from collections.abc import AsyncGenerator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database.session import create_engine_from_url, get_db, init_db
from app.main import app
from app.services.policy_service import invalidate_policy_cache, seed_builtin_policies


@pytest_asyncio.fixture()
async def test_db_session(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated temporary SQLite async session per test."""
    invalidate_policy_cache()
    db_file = tmp_path / "test_axiom.db"
    eng = create_engine_from_url(f"sqlite+aiosqlite:///{db_file}")
    await init_db(eng)
    session_factory = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        await seed_builtin_policies(session)
        yield session

    await eng.dispose()


@pytest_asyncio.fixture()
async def client(tmp_path) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to an isolated test database."""
    invalidate_policy_cache()
    db_file = tmp_path / "test_api_axiom.db"
    eng = create_engine_from_url(f"sqlite+aiosqlite:///{db_file}")
    await init_db(eng)
    session_factory = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as seed_sess:
        await seed_builtin_policies(seed_sess)

    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await eng.dispose()
