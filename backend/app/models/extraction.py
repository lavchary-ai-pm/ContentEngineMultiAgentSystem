import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Extraction(Base):
    __tablename__ = "extractions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_id = Column(String, ForeignKey("sources.id"), nullable=False)
    insights_json = Column(Text, nullable=False)  # full Extractor output as JSON
    primary_topic = Column(String, nullable=True)
    insight_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    source = relationship("Source", back_populates="extraction")
    angle = relationship("Angle", back_populates="extraction", uselist=False, cascade="all, delete-orphan")
