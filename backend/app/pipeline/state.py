import asyncio
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class BatchPipelineState:
    batch_id: str
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    is_running: bool = False
    override_flags: Dict[str, str] = field(default_factory=dict)


# Global registry (single-user app)
active_pipelines: Dict[str, BatchPipelineState] = {}
