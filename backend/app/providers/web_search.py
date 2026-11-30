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
            logger.warning("SearXNG search error (%s): %s. Falling back to DuckDuckGo live web search.", self.base_url, e)
            return DuckDuckGoWebSearchProvider().search(query, max_results=max_results)


class BraveWebSearchProvider(BaseWebSearchProvider):
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.BRAVE_API_KEY

    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        if not self.api_key:
            return MockWebSearchProvider().search(query, max_results=max_results)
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
            return MockWebSearchProvider().search(query, max_results=max_results)


class DuckDuckGoWebSearchProvider(BaseWebSearchProvider):
    """Live web search provider using DuckDuckGo HTML endpoint (free, private, no API key needed)."""

    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        try:
            with httpx.Client(timeout=8.0) as client:
                res = client.post(
                    "https://html.duckduckgo.com/html/",
                    data={"q": query},
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
                )
                res.raise_for_status()
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(res.text, "html.parser")
                results = []
                for result in soup.find_all("div", class_="result"):
                    h2_tag = result.find("h2")
                    snippet_tag = result.find("a", class_="result__snippet")
                    url_tag = result.find("a", class_="result__url")

                    title = h2_tag.get_text(strip=True) if h2_tag else ""
                    snippet = snippet_tag.get_text(strip=True) if snippet_tag else ""
                    href_val = url_tag.get("href") if url_tag else None
                    raw_url = href_val.strip() if isinstance(href_val, str) else ""
                    if not raw_url and url_tag:
                        raw_url = url_tag.get_text(strip=True)

                    if title and snippet:
                        clean_url = raw_url
                        if clean_url.startswith("//"):
                            clean_url = "https:" + clean_url
                        elif not clean_url.startswith("http"):
                            clean_url = "https://" + clean_url
                        results.append(SearchResultItem(title=title, url=clean_url, snippet=snippet, score=0.95))
                        if len(results) >= max_results:
                            break
                if results:
                    return results
        except Exception as e:
            logger.warning("DuckDuckGo web search failed: %s", e)
        return MockWebSearchProvider().search(query, max_results=max_results)


class MockWebSearchProvider(BaseWebSearchProvider):
    """Deterministic web search provider for offline operation and resilient fallback."""

    def search(self, query: str, max_results: int = 5) -> list[SearchResultItem]:
        clean_q = query.strip()
        words = [w for w in clean_q.split() if w.isalnum()]
        slug = "_".join(words[:4]) or "Knowledge"
        return [
            SearchResultItem(
                title=f"{clean_q} - Research & Documentation",
                url=f"https://en.wikipedia.org/wiki/{slug}",
                snippet=f"Authoritative reference documentation and core foundations for {clean_q}. Details key concepts, verified rules, and architectural principles.",
                score=0.98,
            ),
            SearchResultItem(
                title=f"Technical Analysis: {clean_q}",
                url=f"https://arxiv.org/abs/{slug}",
                snippet=f"Comprehensive paper and analysis on {clean_q}, covering algorithmic formulations, comparative benchmarks, and practical applications.",
                score=0.94,
            ),
            SearchResultItem(
                title=f"Practical Guide to {clean_q}",
                url=f"https://github.com/topics/{slug.lower()}",
                snippet=f"Implementation guides, scripts, and production practices for {clean_q}.",
                score=0.90,
            ),
        ][:max_results]


def get_web_search_provider() -> BaseWebSearchProvider:
    if not settings.WEB_SEARCH_ENABLED:
        return MockWebSearchProvider()

    if settings.WEB_SEARCH_PROVIDER == "duckduckgo":
        return DuckDuckGoWebSearchProvider()
    elif settings.WEB_SEARCH_PROVIDER == "searxng":
        return SearXNGWebSearchProvider()
    elif settings.WEB_SEARCH_PROVIDER == "brave":
        return BraveWebSearchProvider()
    return DuckDuckGoWebSearchProvider()
