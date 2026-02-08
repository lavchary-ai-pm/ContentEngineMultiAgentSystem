import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Draft(Base):
    __tablename__ = "drafts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_id = Column(String, ForeignKey("sources.id"), nullable=False)
    batch_id = Column(String, ForeignKey("batches.id"), nullable=False)
    angle_type = Column(String, nullable=True)
    content = Column(Text, nullable=False)
    character_count = Column(Integer, default=0)
    insights_used = Column(Text, nullable=True)  # JSON array of insight IDs
    revision_count = Column(Integer, default=0)
    user_edit_count = Column(Integer, default=0)
    final_overall_score = Column(Float, nullable=True)
    final_scores_json = Column(Text, nullable=True)  # all 7 scores as JSON
    has_caveats = Column(Boolean, default=False)
    caveat_notes = Column(Text, nullable=True)
    status = Column(String, default="draft")  # draft, posted
    pipeline_started_at = Column(DateTime, nullable=True)
    pipeline_completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    source = relationship("Source", back_populates="drafts")
    batch = relationship("Batch", back_populates="drafts")
    evaluations = relationship("Evaluation", back_populates="draft", cascade="all, delete-orphan")
