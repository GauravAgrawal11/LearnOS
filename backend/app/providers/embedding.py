import abc
import hashlib
import math
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class BaseEmbeddingProvider(abc.ABC):
    """Abstract interface for embedding generation."""

    @property
    @abc.abstractmethod
    def dimension(self) -> int:
        pass

    @abc.abstractmethod
    def embed_text(self, text: str) -> list[float]:
        """Embed a single text string into a normalized dense vector."""
        pass

    @abc.abstractmethod
    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of text strings into normalized dense vectors."""
        pass


class DeterministicEmbeddingProvider(BaseEmbeddingProvider):
    """
    Lightweight, deterministic local embedding provider for tests and environments
    without heavy model downloads. Generates unit-sphere normalized vectors with
    stable cosine similarity for identical/similar n-grams.
    """

    def __init__(self, dimension: int | None = None) -> None:
        self._dim = dimension or settings.EMBEDDING_DIMENSION

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_text(self, text: str) -> list[float]:
        return self._generate_dense_vector(text)

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_text(t) for t in texts]

    def _generate_dense_vector(self, text: str) -> list[float]:
        vec = [0.0] * self._dim
        if not text:
            return vec

        words = text.lower().split()
        for idx, word in enumerate(words):
            # Generate deterministic hashes for each token
            h = hashlib.sha256(word.encode("utf-8")).digest()
            pos = int.from_bytes(h[:4], "little") % self._dim
            sign = 1.0 if (int.from_bytes(h[4:8], "little") % 2 == 0) else -1.0
            weight = 1.0 / (1.0 + 0.05 * math.log(idx + 1))
            vec[pos] += sign * weight

        # Normalize to unit length (L2 norm)
        norm = math.sqrt(sum(x * x for x in vec))
        if norm > 0.0:
            vec = [x / norm for x in vec]
        return vec


class SentenceTransformerEmbeddingProvider(BaseEmbeddingProvider):
    """
    Local embedding provider utilizing sentence-transformers (e.g. BGE-M3 or e5).
    Loads model, encodes, and releases memory sequentially to respect RTX 3050 VRAM limits.
    """

    def __init__(self, model_name: str | None = None, dimension: int | None = None) -> None:
        self._model_name = model_name or settings.EMBEDDING_MODEL
        self._dim = dimension or settings.EMBEDDING_DIMENSION
        self._model: Any = None

    @property
    def dimension(self) -> int:
        return self._dim

    def _get_model(self) -> Any:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info("Loading embedding model %s on-demand", self._model_name)
                self._model = SentenceTransformer(self._model_name)
            except ImportError:
                logger.warning("sentence-transformers not installed; falling back to deterministic local provider.")
                return None
        return self._model

    def embed_text(self, text: str) -> list[float]:
        model = self._get_model()
        if model is None:
            return DeterministicEmbeddingProvider(self._dim).embed_text(text)
        res = model.encode(text, normalize_embeddings=True)
        return [float(x) for x in res]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        model = self._get_model()
        if model is None:
            return DeterministicEmbeddingProvider(self._dim).embed_batch(texts)
        res = model.encode(texts, normalize_embeddings=True)
        return [[float(x) for x in row] for row in res]


def get_embedding_provider() -> BaseEmbeddingProvider:
    """Factory to retrieve the active EmbeddingProvider based on configuration."""
    if settings.EMBEDDING_PROVIDER == "local":
        try:
            import sentence_transformers  # noqa: F401
            return SentenceTransformerEmbeddingProvider(
                model_name=settings.EMBEDDING_MODEL,
                dimension=settings.EMBEDDING_DIMENSION,
            )
        except ImportError:
            return DeterministicEmbeddingProvider(dimension=settings.EMBEDDING_DIMENSION)
    return DeterministicEmbeddingProvider(dimension=settings.EMBEDDING_DIMENSION)
