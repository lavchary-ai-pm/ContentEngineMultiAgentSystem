import json
from dataclasses import dataclass
from typing import Any


@dataclass
class PipelineEvent:
    event_type: str
    data: dict

    def to_sse(self) -> str:
        return f"event: {self.event_type}\ndata: {json.dumps(self.data)}\n\n"
