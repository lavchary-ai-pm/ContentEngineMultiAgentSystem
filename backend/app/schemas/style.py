from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class StyleSettingsResponse(BaseModel):
    id: int
    post_length: str
    tone: str
    content_angle: str
    cta_style: str
    emoji_usage: str
    sentence_structure: str
    never_use_keywords: str
    voice_profile: Optional[str]
    email_recipient: Optional[str]
    app_url: str
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class StyleSettingsUpdate(BaseModel):
    post_length: Optional[str] = None
    tone: Optional[str] = None
    content_angle: Optional[str] = None
    cta_style: Optional[str] = None
    emoji_usage: Optional[str] = None
    sentence_structure: Optional[str] = None
    never_use_keywords: Optional[str] = None
    email_recipient: Optional[str] = None
    app_url: Optional[str] = None
