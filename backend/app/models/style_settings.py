from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime
from app.database import Base

DEFAULT_NEVER_USE = (
    "em dashes, hunt, ship, obsessed, leverage, synergy, game-changer, "
    "deep dive, move the needle, let that sink in, read that again, hot take"
)


class StyleSettings(Base):
    __tablename__ = "style_settings"

    id = Column(Integer, primary_key=True, default=1)
    post_length = Column(String, default="medium")  # short, medium, long
    tone = Column(String, default="conversational")  # formal, conversational, casual
    content_angle = Column(String, default="story_driven")  # data_driven, story_driven, opinion_driven, how_to
    cta_style = Column(String, default="question")  # question, takeaway, call_to_action, none
    emoji_usage = Column(String, default="none")  # none, minimal, liberal
    sentence_structure = Column(String, default="short_punchy")  # short_punchy, mixed, flowing
    never_use_keywords = Column(Text, default=DEFAULT_NEVER_USE)
    voice_profile = Column(Text, nullable=True)
    email_recipient = Column(String, nullable=True)
    app_url = Column(String, default="http://localhost:3000")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
