from __future__ import annotations

from typing import Any

from ..models import PermissionClass, ToolResult
from .base import Tool, registry


class FileAnalyzerTool(Tool):
    name = "file_analyzer"
    permission = PermissionClass.FILE_READ
    fallback = None

    async def run(self, file_path: str, **_: Any) -> ToolResult:
        try:
            summary = await self._analyze(file_path)
            return ToolResult(ok=True, data=summary)
        except Exception as exc:  # noqa: BLE001
            return ToolResult(ok=False, error=str(exc))

    async def _analyze(self, file_path: str) -> dict:
        raise NotImplementedError("Plug in real parsing (pdf/docx/xlsx/csv) here.")


registry.register(FileAnalyzerTool())
