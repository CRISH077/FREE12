from __future__ import annotations

from typing import Any

from ..models import PermissionClass, ToolResult
from .base import Tool, registry


class WebSearchTool(Tool):
    name = "web_search"
    permission = PermissionClass.WEB_SEARCH
    fallback = None  # no safe fallback for missing web access; degrade gracefully upstream

    async def run(self, query: str, max_results: int = 5, **_: Any) -> ToolResult:
        try:
            # Wire this up to your actual search provider (Bing/Serper/Brave/etc).
            results = await self._search(query, max_results)
            return ToolResult(ok=True, data=results)
        except Exception as exc:  # noqa: BLE001
            return ToolResult(ok=False, error=str(exc))

    async def _search(self, query: str, max_results: int) -> list[dict]:
        raise NotImplementedError("Plug in a real search provider client here.")


registry.register(WebSearchTool())
