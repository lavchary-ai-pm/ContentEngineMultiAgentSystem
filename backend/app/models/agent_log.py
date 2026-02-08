import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_id = Column(String, ForeignKey("sources.id"), nullable=True)
    batch_id = Column(String, ForeignKey("batches.id"), nullable=True)
    agent_name = Column(String, nullable=False)  # extractor, researcher, writer, judge
    input_summary = Column(Text, nullable=True)  # first 200 chars of input
    output_summary = Column(Text, nullable=True)  # first 200 chars of output
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)
    success = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    source = relationship("Source", back_populates="agent_logs")
    batch = relationship("Batch", back_populates="agent_logs")
