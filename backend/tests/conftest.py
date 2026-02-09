"""Shared test fixtures: isolated in-memory SQLite database."""

import uuid
import json
import pytest
import pytest_asyncio
from datetime import datetime, timezone, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.database import Base
from app.models.batch import Batch
from app.models.source import Source
from app.models.draft import Draft
from app.models.evaluation import Evaluation


@pytest_asyncio.fixture
async def db():
    """Create an isolated in-memory DB for each test."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


def make_evaluation(
    draft_id: str,
    revision_number: int = 0,
    helpfulness: int = 7,
    harmlessness: int = 7,
    honesty: int = 7,
    hook_strength: int = 7,
    voice_match: int = 7,
    engagement_potential: int = 7,
    clarity: int = 7,
    overall_score: float = 7.0,
    decision: str = "APPROVE",
    feedback: str = "",
    score_reasoning_json: str = None,
    created_at: datetime = None,
) -> Evaluation:
    """Helper to create Evaluation objects with sensible defaults."""
    return Evaluation(
        id=str(uuid.uuid4()),
        draft_id=draft_id,
        revision_number=revision_number,
        helpfulness=helpfulness,
        harmlessness=harmlessness,
        honesty=honesty,
        hook_strength=hook_strength,
        voice_match=voice_match,
        engagement_potential=engagement_potential,
        clarity=clarity,
        overall_score=overall_score,
        decision=decision,
        feedback=feedback,
        score_reasoning_json=score_reasoning_json,
        created_at=created_at or datetime.now(timezone.utc),
    )


async def seed_draft(db: AsyncSession) -> str:
    """Create a minimal Batch -> Source -> Draft chain and return the draft ID."""
    batch_id = str(uuid.uuid4())
    source_id = str(uuid.uuid4())
    draft_id = str(uuid.uuid4())

    db.add(Batch(id=batch_id, source_count=1, status="completed"))
    db.add(Source(id=source_id, batch_id=batch_id, source_type="text", status="completed"))
    db.add(Draft(id=draft_id, source_id=source_id, batch_id=batch_id, content="Test draft content"))
    await db.flush()
    return draft_id
