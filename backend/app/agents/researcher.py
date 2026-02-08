import json
from app.agents.base import BaseAgent
from app.agents.prompts import RESEARCHER_SYSTEM_PROMPT


class ResearcherAgent(BaseAgent):
    async def run(self, extraction: dict) -> dict:
        user_message = (
            f"Here is the structured insight document to analyze:\n\n"
            f"{json.dumps(extraction, indent=2)}"
        )

        response = await self.call(
            system_prompt=RESEARCHER_SYSTEM_PROMPT,
            user_message=user_message,
            agent_name="researcher",
        )

        result = response["result"]
        result.setdefault("selected_angle", "surprising_truth")
        result.setdefault("hook_idea", "")
        result.setdefault("insights_to_use", [])

        return {
            "angle": result,
            "input_tokens": response["input_tokens"],
            "output_tokens": response["output_tokens"],
            "latency_ms": response["latency_ms"],
            "summary": f"Recommended angle: {result.get('selected_angle', 'unknown')} - {result.get('hook_idea', '')[:80]}",
        }
