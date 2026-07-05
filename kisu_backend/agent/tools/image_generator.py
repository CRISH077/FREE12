from __future__ import annotations

from typing import Any, Optional

from ..models import ToolResult
from .base import Tool, registry


class ImageGeneratorTool(Tool):
    name = "image_generator"
    permission = None  # generating from an already-built prompt needs no consent
    fallback = None

    async def run(
        self,
        prompt: str,
        negative_prompt: Optional[str] = None,
        aspect_ratio: str = "1:1",
        **_: Any,
    ) -> ToolResult:
        try:
            image_url = await self._generate(prompt, negative_prompt, aspect_ratio)
            return ToolResult(ok=True, data={"url": image_url, "prompt": prompt})
        except Exception as exc:  # noqa: BLE001
            return ToolResult(ok=False, error=str(exc))

    async def _generate(
        self, prompt: str, negative_prompt: Optional[str], aspect_ratio: str
    ) -> str:
        # Wire this up to your actual image model provider.
        raise NotImplementedError("Plug in a real image generation client here.")


registry.register(ImageGeneratorTool())
