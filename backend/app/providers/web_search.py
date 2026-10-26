import abc
from dataclasses import dataclass

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SearchResultItem:
    title: str
    url: str
    snippet: str
    score: float = 1.0


class BaseWebSearchProvider(abc.ABC):
    """Abstract interface for web search providers."""

    @abc.abstractmethod
    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        """Execute a web search and return snippet results."""
        pass


class SearXNGWebSearchProvider(BaseWebSearchProvider):
    """Local SearXNG instance bound to localhost (default, private, free)."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or settings.SEARXNG_BASE_URL).rstrip("/")

    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.get(
                    f"{self.base_url}/search",
                    params={"q": query, "format": "json"},
                )
                res.raise_for_status()
                data = res.json()
                results = []
                for item in data.get("results", [])[:max_results]:
                    results.append(
                        SearchResultItem(
                            title=item.get("title", ""),
                            url=item.get("url", ""),
                            snippet=item.get("content", ""),
                            score=float(item.get("score", 1.0) or 1.0),
                        )
                    )
                return results
        except Exception as e:
            logger.warning("SearXNG search error (%s): %s", self.base_url, e)
            return []


class BraveWebSearchProvider(BaseWebSearchProvider):
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.BRAVE_API_KEY

    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        if not self.api_key:
            logger.warning("Brave search requested but BRAVE_API_KEY is not set.")
            return []
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.get(
                    "https://api.search.brave.com/res/v1/web/search",
                    headers={"X-Subscription-Token": self.api_key},
                    params={"q": query, "count": max_results},
                )
                res.raise_for_status()
                data = res.json()
                results = []
                for item in data.get("web", {}).get("results", [])[:max_results]:
                    results.append(
                        SearchResultItem(
                            title=item.get("title", ""),
                            url=item.get("url", ""),
                            snippet=item.get("description", ""),
                        )
                    )
                return results
        except Exception as e:
            logger.warning("Brave search failed: %s", e)
            return []


class MockWebSearchProvider(BaseWebSearchProvider):
    """Deterministic web search mock for testing and offline operation."""

    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        return [
            SearchResultItem(
                title=f"Documentation & Research for '{query}'",
                url="https://en.wikipedia.org/wiki/Artificial_intelligence",
                snippet=f"Overview and foundational concepts related to {query}.",
                score=0.95,
            ),
            SearchResultItem(
                title=f"Deep Dive Tutorial: {query}",
                url="https://arxiv.org/abs/1706.03762",
                snippet=f"Comprehensive technical paper and breakdown of {query}.",
                score=0.91,
            ),
        ][:max_results]


def get_web_search_provider() -> BaseWebSearchProvider:
    if not settings.WEB_SEARCH_ENABLED:
        return MockWebSearchProvider()

    if settings.WEB_SEARCH_PROVIDER == "searxng":
        return SearXNGWebSearchProvider()
    elif settings.WEB_SEARCH_PROVIDER == "brave":
        return BraveWebSearchProvider()
    return MockWebSearchProvider()
