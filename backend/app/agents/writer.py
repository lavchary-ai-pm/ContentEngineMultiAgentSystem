import json
from app.agents.base import BaseAgent
from app.agents.prompts import (
    WRITER_SYSTEM_PROMPT,
    WRITER_REVISION_ADDENDUM,
    build_style_instructions,
)


class WriterAgent(BaseAgent):
    def __init__(self):
        super().__init__()
        self.model = "claude-sonnet-4-5-20250929"

    async def run(
        self,
        extraction: dict,
        angle: dict,
        style_settings: dict,
        revision_number: int = 0,
        previous_draft: str = None,
        judge_feedback: str = None,
        historical_lessons: str = "",
    ) -> dict:
        style_instructions = build_style_instructions(style_settings)
        system_prompt = WRITER_SYSTEM_PROMPT.format(style_instructions=style_instructions)

        # Inject cross-session lessons on initial draft only
        if revision_number == 0 and historical_lessons:
            system_prompt += historical_lessons

        if revision_number > 0 and previous_draft and judge_feedback:
            system_prompt += WRITER_REVISION_ADDENDUM.format(
                revision_number=revision_number,
                previous_draft=previous_draft,
                judge_feedback=judge_feedback,
            )

        # Build citation reminder for youtube/article sources
        source_type = extraction.get("source_type", "text")
        citation_block = ""
        if source_type in ("youtube", "article", "podcast"):
            author = extraction.get("author_name", "Unknown")
            title = extraction.get("source_title", "Untitled")
            quotes = extraction.get("best_quotes", [])
            source_url = extraction.get("source_url", "")
            citation_block = (
                f"\n\nMANDATORY CITATION (you MUST include all of these):\n"
                f"- Source type: {source_type}\n"
                f"- Author name: {author} (mention by name in the post)\n"
                f"- Source title: {title} (reference in the post)\n"
            )
            if source_url:
                citation_block += f"- Source URL: {source_url} (mention so readers can find it)\n"
            if quotes:
                citation_block += f"- Use this quote: \"{quotes[0]}\"\n"

        user_message = (
            f"EXTRACTED INSIGHTS:\n{json.dumps(extraction, indent=2)}\n\n"
            f"RECOMMENDED ANGLE:\n{json.dumps(angle, indent=2)}"
            f"{citation_block}\n\n"
            f"Write {'a revised version of' if revision_number > 0 else ''} "
            f"one complete LinkedIn post using these insights and angle."
        )

        response = await self.call(
            system_prompt=system_prompt,
            user_message=user_message,
            agent_name="writer",
        )

        result = response["result"]
        result.setdefault("revision_number", revision_number)
        result.setdefault("content", "")
        result.setdefault("character_count", len(result.get("content", "")))

        return {
            "draft": result,
            "input_tokens": response["input_tokens"],
            "output_tokens": response["output_tokens"],
            "latency_ms": response["latency_ms"],
            "summary": f"Draft v{revision_number}: {len(result.get('content', ''))} chars, angle: {result.get('angle_type', 'unknown')}",
        }
