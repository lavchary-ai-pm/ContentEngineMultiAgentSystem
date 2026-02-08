from typing import Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.models.batch import Batch
from app.models.draft import Draft
from app.models.source import Source
from app.models.evaluation import Evaluation
from app.models.agent_log import AgentLog
from app.schemas.draft import DraftResponse, DraftListResponse, DraftUpdate, AgentTraceItem

router = APIRouter(prefix="/api/v1/drafts", tags=["drafts"])


def build_draft_response(draft: Draft) -> DraftResponse:
    source_title = draft.source.title if draft.source else None
    source_type = draft.source.source_type if draft.source else None

    agent_trace = []
    if hasattr(draft, "_agent_logs"):
        agent_trace = [
            AgentTraceItem(
                agent_name=log.agent_name,
                output_summary=log.output_summary,
                latency_ms=log.latency_ms,
                success=log.success,
                error_message=log.error_message,
                created_at=log.created_at,
            )
            for log in draft._agent_logs
        ]

    return DraftResponse(
        id=draft.id,
        source_id=draft.source_id,
        batch_id=draft.batch_id,
        angle_type=draft.angle_type,
        content=draft.content,
        character_count=draft.character_count,
        insights_used=draft.insights_used,
        revision_count=draft.revision_count,
        final_overall_score=draft.final_overall_score,
        final_scores_json=draft.final_scores_json,
        has_caveats=draft.has_caveats,
        caveat_notes=draft.caveat_notes,
        status=draft.status,
        pipeline_started_at=draft.pipeline_started_at,
        pipeline_completed_at=draft.pipeline_completed_at,
        created_at=draft.created_at,
        updated_at=draft.updated_at,
        source_title=source_title,
        source_type=source_type,
        evaluations=draft.evaluations or [],
        agent_trace=agent_trace,
    )


@router.get("", response_model=DraftListResponse)
async def list_drafts(
    status: Optional[str] = None,
    batch_id: Optional[str] = None,
    min_score: Optional[float] = None,
    max_score: Optional[float] = None,
    search: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Draft)
        .options(selectinload(Draft.evaluations), selectinload(Draft.source))
    )
    count_query = select(func.count(Draft.id))

    if status:
        query = query.where(Draft.status == status)
        count_query = count_query.where(Draft.status == status)
    if batch_id:
        query = query.where(Draft.batch_id == batch_id)
        count_query = count_query.where(Draft.batch_id == batch_id)
    if min_score is not None:
        query = query.where(Draft.final_overall_score >= min_score)
        count_query = count_query.where(Draft.final_overall_score >= min_score)
    if max_score is not None:
        query = query.where(Draft.final_overall_score <= max_score)
        count_query = count_query.where(Draft.final_overall_score <= max_score)
    if search:
        query = query.where(Draft.content.ilike(f"%{search}%"))
        count_query = count_query.where(Draft.content.ilike(f"%{search}%"))

    query = query.order_by(Draft.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    drafts = result.scalars().all()

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    draft_responses = [build_draft_response(d) for d in drafts]
    return DraftListResponse(drafts=draft_responses, total=total)


@router.get("/{draft_id}", response_model=DraftResponse)
async def get_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Draft)
        .options(selectinload(Draft.evaluations), selectinload(Draft.source))
        .where(Draft.id == draft_id)
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    # Get agent logs for this source
    logs_result = await db.execute(
        select(AgentLog)
        .where(AgentLog.source_id == draft.source_id)
        .order_by(AgentLog.created_at.asc())
    )
    draft._agent_logs = logs_result.scalars().all()

    return build_draft_response(draft)


@router.patch("/{draft_id}", response_model=DraftResponse)
async def update_draft(
    draft_id: str, payload: DraftUpdate, db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Draft)
        .options(selectinload(Draft.evaluations), selectinload(Draft.source))
        .where(Draft.id == draft_id)
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    draft.content = payload.content
    draft.character_count = len(payload.content)
    draft.user_edit_count = (draft.user_edit_count or 0) + 1
    draft.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(draft)
    return build_draft_response(draft)


@router.post("/{draft_id}/mark-posted", response_model=DraftResponse)
async def mark_posted(draft_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Draft)
        .options(selectinload(Draft.evaluations), selectinload(Draft.source))
        .where(Draft.id == draft_id)
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    draft.status = "posted" if draft.status != "posted" else "draft"
    draft.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(draft)
    return build_draft_response(draft)


@router.post("/{draft_id}/approve", response_model=DraftResponse)
async def approve_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Draft)
        .options(selectinload(Draft.evaluations), selectinload(Draft.source))
        .where(Draft.id == draft_id)
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    draft.status = "posted"
    draft.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(draft)
    return build_draft_response(draft)


@router.post("/{draft_id}/reject", response_model=DraftResponse)
async def reject_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Draft)
        .options(selectinload(Draft.evaluations), selectinload(Draft.source))
        .where(Draft.id == draft_id)
    )
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    draft.status = "rejected"
    draft.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(draft)
    return build_draft_response(draft)


@router.delete("/{draft_id}", status_code=204)
async def delete_draft(draft_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Draft).where(Draft.id == draft_id))
    draft = result.scalar_one_or_none()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    batch_id = draft.batch_id
    await db.delete(draft)

    # Decrement the batch's cached drafts_generated counter
    batch_result = await db.execute(select(Batch).where(Batch.id == batch_id))
    batch = batch_result.scalar_one_or_none()
    if batch and batch.drafts_generated > 0:
        batch.drafts_generated -= 1

    await db.commit()
