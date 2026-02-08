import json
from app.agents.base import BaseAgent
from app.agents.prompts import JUDGE_SYSTEM_PROMPT, build_style_instructions


class JudgeAgent(BaseAgent):
    async def run(
        self,
        draft_content: str,
        extraction: dict,
        angle: dict,
        style_settings: dict,
        revision_number: int = 0,
    ) -> dict:
        style_instructions = build_style_instructions(style_settings)
        system_prompt = JUDGE_SYSTEM_PROMPT.format(style_instructions=style_instructions)

        user_message = (
            f"DRAFT TO EVALUATE (revision {revision_number}):\n\n"
            f"{draft_content}\n\n"
            f"---\n\n"
            f"ORIGINAL SOURCE INSIGHTS (for accuracy checking):\n"
            f"{json.dumps(extraction, indent=2)}\n\n"
            f"ANGLE USED:\n{json.dumps(angle, indent=2)}\n\n"
            f"Evaluate this draft against all 7 criteria. Be thorough and honest."
        )

        response = await self.call(
            system_prompt=system_prompt,
            user_message=user_message,
            agent_name="judge",
            max_tokens=8192,
        )

        result = response["result"]
        scores = result.get("scores", {})

        # Calculate overall score if not provided
        if "overall_score" not in result or result["overall_score"] is None:
            score_values = [
                scores.get("helpfulness", 5),
                scores.get("harmlessness", 5),
                scores.get("honesty", 5),
                scores.get("hook_strength", 5),
                scores.get("voice_match", 5),
                scores.get("engagement_potential", 5),
                scores.get("clarity", 5),
            ]
            result["overall_score"] = round(sum(score_values) / len(score_values), 1)

        # Set decision based on score if not provided
        if "decision" not in result:
            result["decision"] = "APPROVE" if result["overall_score"] >= 7.0 else "REVISE"

        result.setdefault("feedback", "")
        result.setdefault("revision_number", revision_number)

        return {
            "evaluation": result,
            "input_tokens": response["input_tokens"],
            "output_tokens": response["output_tokens"],
            "latency_ms": response["latency_ms"],
            "summary": f"Score: {result['overall_score']}/10 - {result['decision']}",
        }
