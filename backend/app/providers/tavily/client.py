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
        self._client = http_client or httpx.AsyncClient(http2=True, timeout=2.5)
        self._owns_client = http_client is None

    async def search(
        self,
        query: str,
        max_results: int = 3,
        search_depth: str = "basic",
    ) -> list[SearchResult]:
        payload = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": search_depth,
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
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
                )
            )
        return out

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()
