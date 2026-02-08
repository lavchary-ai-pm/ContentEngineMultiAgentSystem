from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class SourceInput(BaseModel):
    source_type: str = Field(..., pattern="^(youtube|article|text)$")
    content: str = Field(..., min_length=1)
    title: Optional[str] = None


class BatchCreate(BaseModel):
    sources: list[SourceInput] = Field(..., min_length=1, max_length=5)


class SourceResponse(BaseModel):
    id: str
    batch_id: str
    source_type: str
    url: Optional[str]
    title: Optional[str]
    word_count: Optional[int]
    status: str
    error_message: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class BatchResponse(BaseModel):
    id: str
    source_count: int
    drafts_generated: int
    status: str
    email_sent: bool
    created_at: datetime
    completed_at: Optional[datetime]
    sources: list[SourceResponse] = []

    model_config = {"from_attributes": True}


class BatchListResponse(BaseModel):
    batches: list[BatchResponse]
    total: int
