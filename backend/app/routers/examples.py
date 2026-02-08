from __future__ import annotations

import asyncio
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
import anthropic

from app.database import get_db
from app.config import get_settings
from app.models.example_post import ExamplePost
from app.models.style_settings import StyleSettings
from app.schemas.example_post import (
    ExamplePostCreate,
    ExamplePostResponse,
    ExamplePostsListResponse,
    VoiceProfileResponse,
)
from app.agents.prompts import VOICE_ANALYSIS_PROMPT

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/settings/examples", tags=["examples"])

MAX_EXAMPLES = 10
MIN_EXAMPLES_FOR_ANALYSIS = 2


async def _get_or_create_settings(db: AsyncSession) -> StyleSettings:
    result = await db.execute(select(StyleSettings).where(StyleSettings.id == 1))
    settings = result.scalar_one_or_none()
    if not settings:
        settings = StyleSettings(id=1)
        db.add(settings)
        await db.commit()
        await db.refresh(settings)
    return settings


async def _count_active_examples(db: AsyncSession) -> int:
    result = await db.execute(
        select(func.count()).select_from(ExamplePost).where(ExamplePost.is_active == True)
    )
    return result.scalar() or 0


async def _run_voice_analysis(db: AsyncSession) -> str | None:
    """Analyze active examples and store voice profile. Returns the profile text."""
    result = await db.execute(
        select(ExamplePost)
        .where(ExamplePost.is_active == True)
        .order_by(ExamplePost.sort_order)
    )
    examples = result.scalars().all()

    if len(examples) < MIN_EXAMPLES_FOR_ANALYSIS:
        return None

    examples_text = "\n\n---\n\n".join(
        f"EXAMPLE {i+1}:\n{ex.content}" for i, ex in enumerate(examples)
    )

    user_message = f"Analyze these {len(examples)} LinkedIn posts by the same author:\n\n{examples_text}"

    config = get_settings()
    client = anthropic.Anthropic(api_key=config.anthropic_api_key)

    response = await asyncio.to_thread(
        client.messages.create,
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=VOICE_ANALYSIS_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    profile_text = response.content[0].text.strip()

    settings = await _get_or_create_settings(db)
    settings.voice_profile = profile_text
    await db.commit()

    return profile_text


@router.get("", response_model=ExamplePostsListResponse)
async def list_examples(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ExamplePost).order_by(ExamplePost.sort_order, ExamplePost.created_at)
    )
    examples = result.scalars().all()

    settings = await _get_or_create_settings(db)

    return ExamplePostsListResponse(
        examples=examples,
        voice_profile=settings.voice_profile,
        example_count=len(examples),
    )


@router.post("", response_model=ExamplePostResponse, status_code=201)
async def add_example(
    payload: ExamplePostCreate, db: AsyncSession = Depends(get_db)
):
    count = await _count_active_examples(db)
    if count >= MAX_EXAMPLES:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_EXAMPLES} examples allowed")

    example = ExamplePost(
        content=payload.content,
        label=payload.label,
        word_count=len(payload.content.split()),
        sort_order=count,
    )
    db.add(example)
    await db.commit()
    await db.refresh(example)

    # Auto-analyze if enough examples
    active_count = await _count_active_examples(db)
    if active_count >= MIN_EXAMPLES_FOR_ANALYSIS:
        try:
            await _run_voice_analysis(db)
        except Exception as e:
            logger.error(f"Auto-analysis failed after adding example: {e}")

    return example


@router.delete("/{example_id}", status_code=204)
async def delete_example(example_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ExamplePost).where(ExamplePost.id == example_id)
    )
    example = result.scalar_one_or_none()
    if not example:
        raise HTTPException(status_code=404, detail="Example not found")

    await db.delete(example)
    await db.commit()

    # Re-analyze with remaining examples
    active_count = await _count_active_examples(db)
    if active_count >= MIN_EXAMPLES_FOR_ANALYSIS:
        try:
            await _run_voice_analysis(db)
        except Exception as e:
            logger.error(f"Auto-analysis failed after deleting example: {e}")
    elif active_count < MIN_EXAMPLES_FOR_ANALYSIS:
        # Clear voice profile if not enough examples remain
        settings = await _get_or_create_settings(db)
        settings.voice_profile = None
        await db.commit()


@router.post("/analyze", response_model=VoiceProfileResponse)
async def analyze_examples(db: AsyncSession = Depends(get_db)):
    active_count = await _count_active_examples(db)
    if active_count < MIN_EXAMPLES_FOR_ANALYSIS:
        raise HTTPException(
            status_code=400,
            detail=f"Need at least {MIN_EXAMPLES_FOR_ANALYSIS} examples to analyze (have {active_count})",
        )

    try:
        profile = await _run_voice_analysis(db)
    except Exception as e:
        logger.error(f"Voice analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

    return VoiceProfileResponse(
        voice_profile=profile,
        analyzed_from_count=active_count,
    )
