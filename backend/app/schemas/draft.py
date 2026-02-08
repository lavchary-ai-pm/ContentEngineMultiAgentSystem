from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class EvaluationResponse(BaseModel):
    id: str
    revision_number: int
    helpfulness: Optional[int]
    harmlessness: Optional[int]
    honesty: Optional[int]
    hook_strength: Optional[int]
    voice_match: Optional[int]
    engagement_potential: Optional[int]
    clarity: Optional[int]
    overall_score: Optional[float]
    decision: Optional[str]
    feedback: Optional[str]
    score_reasoning_json: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentTraceItem(BaseModel):
    agent_name: str
    output_summary: Optional[str]
    latency_ms: Optional[int]
    success: bool
    error_message: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class DraftResponse(BaseModel):
    id: str
    source_id: str
    batch_id: str
    angle_type: Optional[str]
    content: str
    character_count: int
    insights_used: Optional[str]
    revision_count: int
    user_edit_count: int = 0
    final_overall_score: Optional[float]
    final_scores_json: Optional[str]
    has_caveats: bool
    caveat_notes: Optional[str]
    status: str
    pipeline_started_at: Optional[datetime]
    pipeline_completed_at: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    source_title: Optional[str] = None
    source_type: Optional[str] = None
    evaluations: list[EvaluationResponse] = []
    agent_trace: list[AgentTraceItem] = []

    model_config = {"from_attributes": True}


class DraftListResponse(BaseModel):
    drafts: list[DraftResponse]
    total: int


class DraftUpdate(BaseModel):
    content: str = Field(..., min_length=1)
