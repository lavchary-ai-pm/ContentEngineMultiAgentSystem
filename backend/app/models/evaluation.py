import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Evaluation(Base):
    __tablename__ = "evaluations"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    draft_id = Column(String, ForeignKey("drafts.id"), nullable=False)
    revision_number = Column(Integer, default=0)
    helpfulness = Column(Integer, nullable=True)
    harmlessness = Column(Integer, nullable=True)
    honesty = Column(Integer, nullable=True)
    hook_strength = Column(Integer, nullable=True)
    voice_match = Column(Integer, nullable=True)
    engagement_potential = Column(Integer, nullable=True)
    clarity = Column(Integer, nullable=True)
    overall_score = Column(Float, nullable=True)
    decision = Column(String, nullable=True)  # APPROVE, REVISE
    feedback = Column(Text, nullable=True)
    score_reasoning_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    draft = relationship("Draft", back_populates="evaluations")
