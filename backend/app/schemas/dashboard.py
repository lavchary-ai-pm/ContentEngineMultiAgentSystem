from pydantic import BaseModel
from typing import Optional


class PipelineStats(BaseModel):
    total_sources: int
    total_drafts: int
    total_batches: int
    input_to_draft_rate: float  # % of sources that produced a draft
    input_to_approved_rate: float  # % of drafts marked as posted/approved by user
    first_pass_approval_rate: float  # % of drafts approved by Judge on first pass (0 revisions)
    rejection_after_max_revisions_rate: float  # % of drafts with caveats after max rounds
    avg_time_to_approval_seconds: Optional[float]  # avg pipeline duration (source to approval-ready)
    avg_overall_score: Optional[float]
    avg_revision_rounds: float  # avg Writer-Judge revision loops per draft
    user_edit_rate: float  # % of drafts manually edited by user
    avg_edits_per_draft: float  # avg manual edits per draft


class ScoreDistribution(BaseModel):
    green: int  # 8-10
    yellow: int  # 6-7
    red: int  # 1-5


class CriterionAverage(BaseModel):
    criterion: str
    average_score: float


class AnglePerformance(BaseModel):
    angle_type: str
    count: int
    avg_score: float


class RecentBatch(BaseModel):
    id: str
    source_count: int
    drafts_generated: int
    avg_score: Optional[float]
    status: str
    created_at: str
    success_rate: float
