"""Broadcasts ProgressEvents to any client subscribed to a session's SSE stream."""
from __future__ import annotations

import asyncio
from collections import defaultdict

from .models import ProgressEvent


class ProgressBus:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue]] = defaultdict(list)

    def subscribe(self, session_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._queues[session_id].append(q)
        return q

    def unsubscribe(self, session_id: str, q: asyncio.Queue) -> None:
        if q in self._queues.get(session_id, []):
            self._queues[session_id].remove(q)

    async def publish(self, event: ProgressEvent) -> None:
        for q in self._queues.get(event.session_id, []):
            await q.put(event)


progress_bus = ProgressBus()
