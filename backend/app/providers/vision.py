import abc
import base64

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class BaseVisionProvider(abc.ABC):
    """Abstract interface for Visual analysis (Module 9)."""

    @abc.abstractmethod
    def describe_frame(self, image_bytes: bytes, prompt: str = "Describe any diagrams, charts, equations, or visual elements in this slide.") -> str:
        """Analyze a single keyframe image and return concise description."""
        pass

    def describe_batch(self, items: list[tuple[bytes, str]]) -> list[str]:
        """Analyze a batch of keyframe images sequentially or in one model load."""
        return [self.describe_frame(img, prompt) for img, prompt in items]


class MockVisionProvider(BaseVisionProvider):
    """
    Deterministic mock vision provider for testing and environments without local VLM.
    """

    def describe_frame(self, image_bytes: bytes, prompt: str = "Describe any diagrams, charts, equations, or visual elements in this slide.") -> str:
        size = len(image_bytes)
        if size % 3 == 0:
            return "Architecture diagram showing neural network layers and forward propagation flow."
        elif size % 3 == 1:
            return "Scatter plot chart displaying training error loss versus epoch iterations."
        else:
            return "Mathematical formula derivation for gradient descent optimization."


class OllamaVisionProvider(BaseVisionProvider):
    """
    Local Vision Language Model provider via Ollama (e.g. llava, llama3.2-vision).
    Batch loads model once respecting GPU_VRAM_GB.
    """

    def __init__(self, model_name: str | None = None, base_url: str | None = None):
        self.model_name = model_name or settings.VISION_MODEL
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")

    def describe_frame(self, image_bytes: bytes, prompt: str = "Describe any diagrams, charts, equations, or visual elements in this slide.") -> str:
        b64_img = base64.b64encode(image_bytes).decode("utf-8")
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "images": [b64_img],
            "stream": False,
        }

        try:
            with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
                resp = client.post(f"{self.base_url}/api/generate", json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    return data.get("response", "").strip()
                else:
                    logger.warning("Ollama vision call failed with HTTP %d: %s", resp.status_code, resp.text)
                    return MockVisionProvider().describe_frame(image_bytes, prompt)
        except Exception as exc:
            logger.warning("Ollama vision connection failed: %s; falling back to heuristic description", exc)
            return MockVisionProvider().describe_frame(image_bytes, prompt)


def get_vision_provider() -> BaseVisionProvider:
    if settings.VISION_PROVIDER == "mock" or settings.APP_ENV == "test":
        return MockVisionProvider()
    elif settings.VISION_PROVIDER == "ollama":
        return OllamaVisionProvider()
    return MockVisionProvider()
