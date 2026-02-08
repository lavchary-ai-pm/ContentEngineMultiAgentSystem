from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime


class ExamplePostCreate(BaseModel):
    content: str
    label: Optional[str] = None

    @field_validator("content")
    @classmethod
    def content_min_words(cls, v: str) -> str:
        word_count = len(v.split())
        if word_count < 50:
            raise ValueError(f"Example post must be at least 50 words (got {word_count})")
        return v


class ExamplePostResponse(BaseModel):
    id: str
    content: str
    label: Optional[str]
    word_count: int
    is_active: bool
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ExamplePostsListResponse(BaseModel):
    examples: list[ExamplePostResponse]
    voice_profile: Optional[str]
    example_count: int


class VoiceProfileResponse(BaseModel):
    voice_profile: Optional[str]
    analyzed_from_count: int
