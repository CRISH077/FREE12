from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from ..models import PermissionClass, ToolResult


class Tool(ABC):
    name: str
    permission: Optional[PermissionClass] = None  # None => no gate needed
    fallback: Optional[str] = None  # name of another registered tool to try on failure

    @abstractmethod
    async def run(self, **kwargs: Any) -> ToolResult:
        ...


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            raise KeyError(f"Unknown tool '{name}'")
        return self._tools[name]

    def __contains__(self, name: str) -> bool:
        return name in self._tools


registry = ToolRegistry()
