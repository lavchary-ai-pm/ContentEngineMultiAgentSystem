import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Angle(Base):
    __tablename__ = "angles"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    extraction_id = Column(String, ForeignKey("extractions.id"), nullable=False)
    angle_type = Column(String, nullable=False)  # surprising_truth, personal_take, practical_framework
    angle_json = Column(Text, nullable=False)  # full Researcher output as JSON
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    extraction = relationship("Extraction", back_populates="angle")
