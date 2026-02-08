import json
import re
import time
import asyncio
import anthropic
from app.config import get_settings


class AgentError(Exception):
    def __init__(self, agent_name: str, message: str):
        self.agent_name = agent_name
        super().__init__(f"[{agent_name}] {message}")


def extract_json(text: str) -> dict:
    """Extract JSON from agent response, handling markdown fences and extra text."""
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown code fences
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence_match:
        try:
            return json.loads(fence_match.group(1))
        except json.JSONDecodeError:
            pass

    # Try finding JSON object in the text
    brace_match = re.search(r"\{[\s\S]*\}", text)
    if brace_match:
        try:
            return json.loads(brace_match.group(0))
        except json.JSONDecodeError:
            pass

    raise json.JSONDecodeError("No valid JSON found in response", text, 0)


class BaseAgent:
    def __init__(self):
        settings = get_settings()
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self.model = "claude-haiku-4-5-20251001"

    async def call(
        self,
        system_prompt: str,
        user_message: str,
        agent_name: str,
        max_tokens: int = 4096,
    ) -> dict:
        """Call the agent and return parsed JSON response with metadata."""
        start = time.monotonic()

        try:
            response = await asyncio.to_thread(
                self.client.messages.create,
                model=self.model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )

            content = response.content[0].text
            duration_ms = int((time.monotonic() - start) * 1000)

            try:
                parsed = extract_json(content)
            except json.JSONDecodeError:
                # Retry once with explicit JSON instruction
                retry_response = await asyncio.to_thread(
                    self.client.messages.create,
                    model=self.model,
                    max_tokens=max_tokens,
                    system=system_prompt,
                    messages=[
                        {"role": "user", "content": user_message},
                        {"role": "assistant", "content": content},
                        {
                            "role": "user",
                            "content": "Your response was not valid JSON. Please respond with ONLY a valid JSON object, no other text.",
                        },
                    ],
                )
                retry_content = retry_response.content[0].text
                parsed = extract_json(retry_content)
                duration_ms = int((time.monotonic() - start) * 1000)

                # Update token counts to include retry
                response = retry_response

            return {
                "result": parsed,
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "latency_ms": duration_ms,
            }

        except json.JSONDecodeError as e:
            duration_ms = int((time.monotonic() - start) * 1000)
            import logging
            logging.getLogger(__name__).error(
                f"[{agent_name}] JSON parse failed. Response preview: {content[:500] if content else '(empty)'}"
            )
            raise AgentError(agent_name, f"Failed to parse JSON after retry: {e}")
        except anthropic.APIError as e:
            duration_ms = int((time.monotonic() - start) * 1000)
            raise AgentError(agent_name, f"API error: {e}")
        except Exception as e:
            duration_ms = int((time.monotonic() - start) * 1000)
            raise AgentError(agent_name, str(e))
