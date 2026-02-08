import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Boolean, DateTime
from sqlalchemy.orm import relationship
from app.database import Base


class Batch(Base):
    __tablename__ = "batches"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_count = Column(Integer, default=0)
    drafts_generated = Column(Integer, default=0)
    status = Column(String, default="pending")  # pending, processing, completed, failed
    email_sent = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)

    sources = relationship("Source", back_populates="batch", cascade="all, delete-orphan")
    drafts = relationship("Draft", back_populates="batch", cascade="all, delete-orphan")
    agent_logs = relationship("AgentLog", back_populates="batch", cascade="all, delete-orphan")
