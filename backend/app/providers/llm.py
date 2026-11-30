import abc
from collections.abc import AsyncGenerator, Generator

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class BaseLLMProvider(abc.ABC):
    """Abstract interface for LLM completions and streaming."""

    @abc.abstractmethod
    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Generate a complete text response."""
        pass

    @abc.abstractmethod
    def stream_generate(
        self, prompt: str, system_prompt: str | None = None
    ) -> Generator[str]:
        """Stream generated text chunks synchronously."""
        pass

    @abc.abstractmethod
    def astream_generate(
        self, prompt: str, system_prompt: str | None = None
    ) -> AsyncGenerator[str]:
        """Stream generated text chunks asynchronously."""
        pass


class OllamaLLMProvider(BaseLLMProvider):
    """Local LLM provider using Ollama running on loopback."""

    def __init__(self, base_url: str | None = None, model: str | None = None) -> None:
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.LLM_MODEL

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        full_system = system_prompt or "You are LearnOS, a grounded personal learning assistant."
        try:
            with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
                res = client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "system": full_system,
                        "stream": False,
                    },
                )
                res.raise_for_status()
                return str(res.json().get("response", ""))
        except Exception as e:
            logger.warning("Ollama call failed (%s); fallback to simulated response: %s", self.base_url, e)
            return self._fallback_generate(prompt)

    def stream_generate(
        self, prompt: str, system_prompt: str | None = None
    ) -> Generator[str]:
        full_system = system_prompt or "You are LearnOS, a grounded personal learning assistant."
        try:
            with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
                with client.stream(
                    "POST",
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "system": full_system,
                        "stream": True,
                    },
                ) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if line:
                            import json
                            try:
                                chunk = json.loads(line)
                                text = chunk.get("response", "")
                                if text:
                                    yield text
                            except Exception:
                                pass
        except Exception as e:
            logger.warning("Ollama stream failed (%s); streaming fallback: %s", self.base_url, e)
            fallback = self._fallback_generate(prompt)
            for word in fallback.split(" "):
                yield word + " "

    async def astream_generate(
        self, prompt: str, system_prompt: str | None = None
    ) -> AsyncGenerator[str]:
        full_system = system_prompt or "You are LearnOS, a grounded personal learning assistant."
        try:
            async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "system": full_system,
                        "stream": True,
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line:
                            import json
                            try:
                                chunk = json.loads(line)
                                text = chunk.get("response", "")
                                if text:
                                    yield text
                            except Exception:
                                pass
        except Exception as e:
            logger.warning("Ollama async stream failed; yielding fallback response: %s", e)
            fallback = self._fallback_generate(prompt)
            for word in fallback.split(" "):
                yield word + " "

    def _fallback_generate(self, prompt: str) -> str:
        return (
            "Based strictly on the provided course material, the concepts are described in detail. "
            "Ensure Ollama is running (`ollama serve`) with model `"
            f"{self.model}` for live local generation."
        )


class MockLLMProvider(BaseLLMProvider):
    """Deterministic mock provider for testing and offline environments."""

    def __init__(self, response_text: str = "This is a grounded answer from the verified source materials.") -> None:
        self.response_text = response_text

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        return self.response_text

    def stream_generate(
        self, prompt: str, system_prompt: str | None = None
    ) -> Generator[str]:
        for word in self.response_text.split(" "):
            yield word + " "

    async def astream_generate(
        self, prompt: str, system_prompt: str | None = None
    ) -> AsyncGenerator[str]:
        for word in self.response_text.split(" "):
            yield word + " "


def get_llm_provider() -> BaseLLMProvider:
    if settings.APP_ENV == "test":
        return MockLLMProvider()
    if settings.LLM_PROVIDER == "ollama":
        return OllamaLLMProvider()
    return MockLLMProvider()
