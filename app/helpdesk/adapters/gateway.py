from openai import OpenAI

from ..ports import LLMGateway

MAX_OUTPUT_TOKENS = 2000


class OpenAIGateway(LLMGateway):
    """Único componente que fala com o gateway, no formato Chat Completions."""

    def __init__(self, base_url: str, api_key: str) -> None:
        self._client = OpenAI(base_url=base_url, api_key=api_key)

    def complete(self, capability: str, task: str, content: str) -> str:
        response = self._client.chat.completions.create(
            model=capability,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
        )
        return response.choices[0].message.content
