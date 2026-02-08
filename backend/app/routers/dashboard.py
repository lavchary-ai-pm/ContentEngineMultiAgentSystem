from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case
from app.database import get_db
from app.models.batch import Batch
from app.models.source import Source
from app.models.draft import Draft
from app.models.evaluation import Evaluation
from app.schemas.dashboard import (
    PipelineStats,
    ScoreDistribution,
    CriterionAverage,
    AnglePerformance,
    RecentBatch,
)

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=PipelineStats)
async def get_stats(db: AsyncSession = Depends(get_db)):
    # Total sources (only completed - excludes failed/pending/skipped)
    total_sources_result = await db.execute(
        select(func.count(Source.id)).where(Source.status == "completed")
    )
    total_sources = total_sources_result.scalar() or 0

    # Total drafts (actual rows in DB)
    total_drafts_result = await db.execute(select(func.count(Draft.id)))
    total_drafts = total_drafts_result.scalar() or 0

    # Total batches (only completed or failed - excludes pending/stuck)
    total_batches_result = await db.execute(
        select(func.count(Batch.id)).where(Batch.status.in_(["completed", "failed"]))
    )
    total_batches = total_batches_result.scalar() or 0

    # Input-to-draft rate (drafts produced from completed sources)
    input_to_draft_rate = (total_drafts / total_sources * 100) if total_sources > 0 else 0

    # Input-to-approved rate (posted/approved drafts as % of total drafts)
    posted_result = await db.execute(
        select(func.count(Draft.id)).where(Draft.status == "posted")
    )
    posted_count = posted_result.scalar() or 0
    input_to_approved_rate = (posted_count / total_drafts * 100) if total_drafts > 0 else 0

    # First-pass human approval rate (approved without any manual edits)
    first_pass_result = await db.execute(
        select(func.count(Draft.id)).where(
            Draft.status == "posted",
            Draft.user_edit_count == 0,
        )
    )
    first_pass_count = first_pass_result.scalar() or 0
    first_pass_approval_rate = (first_pass_count / posted_count * 100) if posted_count > 0 else 0

    # Rejection after max revisions (has_caveats == True)
    caveat_result = await db.execute(
        select(func.count(Draft.id)).where(Draft.has_caveats == True)
    )
    caveat_count = caveat_result.scalar() or 0
    rejection_rate = (caveat_count / total_drafts * 100) if total_drafts > 0 else 0

    # Avg time to approval
    avg_time_result = await db.execute(
        select(
            func.avg(
                func.julianday(Draft.pipeline_completed_at) - func.julianday(Draft.pipeline_started_at)
            )
        ).where(
            Draft.pipeline_started_at.isnot(None),
            Draft.pipeline_completed_at.isnot(None),
        )
    )
    avg_time_days = avg_time_result.scalar()
    avg_time_seconds = avg_time_days * 86400 if avg_time_days else None

    # Avg overall score
    avg_score_result = await db.execute(
        select(func.avg(Draft.final_overall_score)).where(
            Draft.final_overall_score.isnot(None)
        )
    )
    avg_score = avg_score_result.scalar()

    # Avg Writer-Judge revision rounds
    avg_revisions_result = await db.execute(
        select(func.avg(Draft.revision_count))
    )
    avg_revisions = avg_revisions_result.scalar() or 0

    # User manual edit rate (% of drafts user edited at least once)
    user_edited_result = await db.execute(
        select(func.count(Draft.id)).where(Draft.user_edit_count > 0)
    )
    user_edited_count = user_edited_result.scalar() or 0
    user_edit_rate = (user_edited_count / total_drafts * 100) if total_drafts > 0 else 0

    # Avg manual edits per draft
    avg_user_edits_result = await db.execute(
        select(func.avg(Draft.user_edit_count))
    )
    avg_user_edits = avg_user_edits_result.scalar() or 0

    return PipelineStats(
        total_sources=total_sources,
        total_drafts=total_drafts,
        total_batches=total_batches,
        input_to_draft_rate=round(input_to_draft_rate, 1),
        input_to_approved_rate=round(input_to_approved_rate, 1),
        first_pass_approval_rate=round(first_pass_approval_rate, 1),
        rejection_after_max_revisions_rate=round(rejection_rate, 1),
        avg_time_to_approval_seconds=round(avg_time_seconds, 1) if avg_time_seconds else None,
        avg_overall_score=round(avg_score, 2) if avg_score else None,
        avg_revision_rounds=round(float(avg_revisions), 2),
        user_edit_rate=round(user_edit_rate, 1),
        avg_edits_per_draft=round(float(avg_user_edits), 2),
    )


@router.get("/score-distribution", response_model=ScoreDistribution)
async def get_score_distribution(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(
            func.sum(case((Draft.final_overall_score >= 8, 1), else_=0)).label("green"),
            func.sum(case((Draft.final_overall_score.between(6, 7.99), 1), else_=0)).label("yellow"),
            func.sum(case((Draft.final_overall_score < 6, 1), else_=0)).label("red"),
        ).where(Draft.final_overall_score.isnot(None))
    )
    row = result.one()
    return ScoreDistribution(
        green=row.green or 0,
        yellow=row.yellow or 0,
        red=row.red or 0,
    )


@router.get("/criteria-performance", response_model=list[CriterionAverage])
async def get_criteria_performance(db: AsyncSession = Depends(get_db)):
    criteria = [
        "helpfulness", "harmlessness", "honesty",
        "hook_strength", "voice_match", "engagement_potential", "clarity",
    ]

    result = await db.execute(
        select(
            func.avg(Evaluation.helpfulness),
            func.avg(Evaluation.harmlessness),
            func.avg(Evaluation.honesty),
            func.avg(Evaluation.hook_strength),
            func.avg(Evaluation.voice_match),
            func.avg(Evaluation.engagement_potential),
            func.avg(Evaluation.clarity),
        )
    )
    row = result.one()

    return [
        CriterionAverage(
            criterion=criteria[i],
            average_score=round(float(row[i]), 2) if row[i] else 0,
        )
        for i in range(len(criteria))
    ]


@router.get("/angle-performance", response_model=list[AnglePerformance])
async def get_angle_performance(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(
            Draft.angle_type,
            func.count(Draft.id),
            func.avg(Draft.final_overall_score),
        )
        .where(Draft.angle_type.isnot(None))
        .group_by(Draft.angle_type)
    )

    return [
        AnglePerformance(
            angle_type=row[0],
            count=row[1],
            avg_score=round(float(row[2]), 2) if row[2] else 0,
        )
        for row in result.all()
    ]


@router.get("/recent-batches", response_model=list[RecentBatch])
async def get_recent_batches(limit: int = 10, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Batch)
        .order_by(Batch.created_at.desc())
        .limit(limit)
    )
    batches = result.scalars().all()

    recent = []
    for batch in batches:
        # Count actual remaining drafts (excludes deleted ones)
        draft_count_result = await db.execute(
            select(func.count(Draft.id)).where(Draft.batch_id == batch.id)
        )
        actual_drafts = draft_count_result.scalar() or 0

        # Get avg score for this batch's drafts
        score_result = await db.execute(
            select(func.avg(Draft.final_overall_score))
            .where(Draft.batch_id == batch.id, Draft.final_overall_score.isnot(None))
        )
        avg_score = score_result.scalar()

        success_rate = (
            (actual_drafts / batch.source_count * 100)
            if batch.source_count > 0
            else 0
        )

        recent.append(
            RecentBatch(
                id=batch.id,
                source_count=batch.source_count,
                drafts_generated=actual_drafts,
                avg_score=round(float(avg_score), 2) if avg_score else None,
                status=batch.status,
                created_at=batch.created_at.isoformat() if batch.created_at else "",
                success_rate=round(success_rate, 1),
            )
        )

    return recent
