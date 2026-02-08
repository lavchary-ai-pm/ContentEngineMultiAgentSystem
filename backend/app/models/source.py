import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class Source(Base):
    __tablename__ = "sources"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_id = Column(String, ForeignKey("batches.id"), nullable=False)
    source_type = Column(String, nullable=False)  # youtube, article, text
    url = Column(Text, nullable=True)
    title = Column(String, nullable=True)
    raw_content = Column(Text, nullable=True)  # user-provided text or extracted text
    extracted_text = Column(Text, nullable=True)  # text after extraction
    word_count = Column(Integer, nullable=True)
    status = Column(String, default="pending")  # pending, processing, completed, failed, skipped
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    batch = relationship("Batch", back_populates="sources")
    extraction = relationship("Extraction", back_populates="source", uselist=False, cascade="all, delete-orphan")
    drafts = relationship("Draft", back_populates="source", cascade="all, delete-orphan")
    agent_logs = relationship("AgentLog", back_populates="source", cascade="all, delete-orphan")
