from __future__ import annotations

import httpx

from app.domain.ports import SearchGroundingProvider, SearchResult


class TavilySearchClient(SearchGroundingProvider):
    """Persistent HTTP/2 Tavily Search client (`https://api.tavily.com/search`)."""

    SEARCH_URL = "https://api.tavily.com/search"

    def __init__(
        self,
        api_key: str,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self._client = http_client or httpx.AsyncClient(http2=True, timeout=3.5)
        self._owns_client = http_client is None

    async def search(
        self,
        query: str,
        max_results: int = 3,
        search_depth: str = "basic",
        *,
        topic: str | None = None,
        time_range: str | None = None,
        country: str | None = None,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
        include_published_date: bool = False,
        filter_by_published_date: bool = False,
    ) -> list[SearchResult]:
        payload: dict[str, object] = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": search_depth,
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
        if topic:
            payload["topic"] = topic
        if time_range:
            payload["time_range"] = time_range
        # Tavily only allows `country` when topic is general (or unset) and depth is basic/advanced.
        effective_topic = (topic or "general").lower()
        if country and effective_topic == "general" and search_depth in ("basic", "advanced"):
            payload["country"] = country
        if include_domains:
            payload["include_domains"] = include_domains
        if exclude_domains:
            payload["exclude_domains"] = exclude_domains
        if include_published_date:
            payload["include_published_date"] = True
        if filter_by_published_date:
            payload["filter_by_published_date"] = True

        resp = await self._client.post(self.SEARCH_URL, json=payload)
        resp.raise_for_status()
        data = resp.json()
        out: list[SearchResult] = []
        for item in data.get("results", []) or []:
            out.append(
                SearchResult(
                    title=str(item.get("title", "")),
                    url=str(item.get("url", "")),
                    content=str(item.get("content", "")),
                    score=float(item.get("score", 0.0) or 0.0),
                    published_date=str(item.get("published_date") or ""),
                )
            )
        return out

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()
