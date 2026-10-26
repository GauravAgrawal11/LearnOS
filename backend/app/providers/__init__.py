"""Pluggable provider interfaces (embeddings, LLM, speech, vision, web search)."""

from app.providers.embedding import (
    BaseEmbeddingProvider,
    DeterministicEmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
    get_embedding_provider,
)
from app.providers.llm import (
    BaseLLMProvider,
    MockLLMProvider,
    OllamaLLMProvider,
    get_llm_provider,
)
from app.providers.speech import (
    BaseSpeechToTextProvider,
    FasterWhisperProvider,
    MockSpeechToTextProvider,
    TranscriptionSegment,
    get_stt_provider,
)
from app.providers.vision import (
    BaseVisionProvider,
    MockVisionProvider,
    OllamaVisionProvider,
    get_vision_provider,
)
from app.providers.web_search import (
    BaseWebSearchProvider,
    BraveWebSearchProvider,
    MockWebSearchProvider,
    SearchResultItem,
    SearXNGWebSearchProvider,
    get_web_search_provider,
)

__all__ = [
    "BaseEmbeddingProvider",
    "DeterministicEmbeddingProvider",
    "SentenceTransformerEmbeddingProvider",
    "get_embedding_provider",
    "BaseLLMProvider",
    "OllamaLLMProvider",
    "MockLLMProvider",
    "get_llm_provider",
    "BaseSpeechToTextProvider",
    "FasterWhisperProvider",
    "MockSpeechToTextProvider",
    "TranscriptionSegment",
    "get_stt_provider",
    "BaseVisionProvider",
    "MockVisionProvider",
    "OllamaVisionProvider",
    "get_vision_provider",
    "BaseWebSearchProvider",
    "SearXNGWebSearchProvider",
    "BraveWebSearchProvider",
    "MockWebSearchProvider",
    "SearchResultItem",
    "get_web_search_provider",
]
