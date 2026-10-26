import math

import pytest

from app.providers.embedding import DeterministicEmbeddingProvider
from app.providers.llm import MockLLMProvider
from app.providers.speech import MockSpeechToTextProvider
from app.providers.web_search import MockWebSearchProvider


def test_deterministic_embedding_provider_shape_and_norm():
    provider = DeterministicEmbeddingProvider(dimension=1024)
    assert provider.dimension == 1024

    vec = provider.embed_text("Deep Learning and Neural Networks")
    assert len(vec) == 1024

    # Unit norm check (L2 norm should be ~1.0)
    norm = math.sqrt(sum(x * x for x in vec))
    assert abs(norm - 1.0) < 1e-4

    # Batch embedding check
    batch = provider.embed_batch(["Linear Algebra", "Calculus and Gradients"])
    assert len(batch) == 2
    assert len(batch[0]) == 1024
    assert len(batch[1]) == 1024


def test_mock_llm_provider_streaming():
    llm = MockLLMProvider("Gradient descent optimizes weights.")
    res = llm.generate("Explain SGD")
    assert "Gradient descent" in res

    # Sync stream
    chunks = list(llm.stream_generate("Explain SGD"))
    assert "".join(chunks).strip() == "Gradient descent optimizes weights."


@pytest.mark.asyncio
async def test_mock_llm_provider_astream():
    llm = MockLLMProvider("Asynchronous token streaming test.")
    chunks = []
    async for chunk in llm.astream_generate("Test prompt"):
        chunks.append(chunk)
    assert "".join(chunks).strip() == "Asynchronous token streaming test."


def test_mock_speech_to_text():
    from pathlib import Path
    stt = MockSpeechToTextProvider()
    segments = stt.transcribe(Path("fake_lecture.mp4"))
    assert len(segments) > 0
    assert segments[0].start_seconds == 0.0
    assert "Mock transcript" in segments[0].text


def test_mock_web_search_provider():
    web = MockWebSearchProvider()
    results = web.search("transformers attention", max_results=2)
    assert len(results) == 2
    assert results[0].url.startswith("https://")
    assert len(results[0].snippet) > 0
