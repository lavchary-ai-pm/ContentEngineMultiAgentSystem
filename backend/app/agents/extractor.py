import json
from app.agents.base import BaseAgent
from app.agents.prompts import EXTRACTOR_SYSTEM_PROMPT


class ExtractorAgent(BaseAgent):
    async def run(self, source_title: str, source_type: str, content: str) -> dict:
        word_count = len(content.split())
        user_message = (
            f"Source title: {source_title}\n"
            f"Source type: {source_type}\n"
            f"Word count: {word_count}\n\n"
            f"Content to analyze:\n\n{content}"
        )

        response = await self.call(
            system_prompt=EXTRACTOR_SYSTEM_PROMPT,
            user_message=user_message,
            agent_name="extractor",
        )

        result = response["result"]
        # Ensure required fields exist
        result.setdefault("source_title", source_title)
        result.setdefault("source_type", source_type)
        result.setdefault("word_count", word_count)
        result.setdefault("insights", [])
        result.setdefault("primary_topic", "Unknown")
        result.setdefault("target_audience", "General professionals")

        return {
            "extraction": result,
            "input_tokens": response["input_tokens"],
            "output_tokens": response["output_tokens"],
            "latency_ms": response["latency_ms"],
            "summary": f"Extracted {len(result.get('insights', []))} insights about {result.get('primary_topic', 'unknown topic')}",
        }
