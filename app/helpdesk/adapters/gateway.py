import asyncio
import logging
from collections.abc import AsyncIterator

from openai import APIError, AsyncOpenAI

from ..ports import LLMGateway
from ..schemas import LLMUnavailable

MAX_OUTPUT_TOKENS = 2000

logger = logging.getLogger("uvicorn.error")


class OpenAIGateway(LLMGateway):
    """Único componente que fala com o gateway, no formato Chat Completions.

    Retry e fallback moram no gateway: aqui o SDK não repete (senão as tentativas se
    multiplicam) e há apenas o teto de tempo de cada capacidade.
    """

    def __init__(self, base_url: str, api_key: str, deadlines: dict[str, float]) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key, max_retries=0, timeout=60)
        self._deadlines = deadlines

    async def complete(self, capability: str, task: str, content: str) -> str:
        try:
            async with asyncio.timeout(self._deadlines[capability]):
                response = await self._create(capability, task, content, stream=False)
        except (APIError, TimeoutError) as error:
            raise self._unavailable(capability, error) from error
        return response.choices[0].message.content

    async def stream(self, capability: str, task: str, content: str) -> AsyncIterator[str]:
        try:
            # O teto vale até o primeiro trecho com texto; depois a geração segue no seu ritmo.
            async with asyncio.timeout(self._deadlines[capability]):
                response = await self._create(capability, task, content, stream=True)
                texts = self._texts(capability, response)
                first = await anext(texts, None)
            if first is None:
                raise LLMUnavailable(capability)
            yield first
            async for text in texts:
                yield text
        except (APIError, TimeoutError) as error:
            raise self._unavailable(capability, error) from error

    async def _texts(self, capability: str, response) -> AsyncIterator[str]:
        finished = False
        async for chunk in response:
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            finished = finished or choice.finish_reason is not None
            if choice.delta.content:
                yield choice.delta.content
        # Stream que acaba sem marcador de fim foi cortado no caminho.
        if not finished:
            raise LLMUnavailable(capability)

    async def _create(self, capability: str, task: str, content: str, stream: bool):
        return await self._client.chat.completions.create(
            model=capability,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
            stream=stream,
        )

    def _unavailable(self, capability: str, error: Exception) -> LLMUnavailable:
        logger.warning("capacidade %s indisponível: %s: %s", capability, type(error).__name__, error)
        return LLMUnavailable(capability)
