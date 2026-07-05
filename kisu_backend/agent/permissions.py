"""Tracks which permission classes have been granted per session/task.

Granting is scoped per *task* by default (one plan/execution run) and can
optionally be promoted to session-wide so the user isn't asked again in the
same chat. Swap the in-memory dicts for Redis/DB rows in production —
the interface is intentionally tiny so that's a drop-in change.
"""
from __future__ import annotations

import asyncio
from typing import Optional

from .models import PermissionClass, PermissionDecision, PermissionRequest


class PermissionGate:
    def __init__(self) -> None:
        # session_id -> set of permanently-granted classes (persists across tasks)
        self._session_grants: dict[str, set[PermissionClass]] = {}
        # task_id -> set of classes granted for this run only
        self._task_grants: dict[str, set[PermissionClass]] = {}
        # request_id -> (session_id, task_id, PermissionRequest)
        self._pending: dict[str, tuple[str, str, PermissionRequest]] = {}
        # request_id -> asyncio.Event, set when a decision arrives
        self._events: dict[str, asyncio.Event] = {}
        self._decisions: dict[str, bool] = {}

    def has_permission(self, session_id: str, task_id: str, perm: PermissionClass) -> bool:
        return (
            perm in self._session_grants.get(session_id, set())
            or perm in self._task_grants.get(task_id, set())
        )

    def create_request(
        self, session_id: str, task_id: str, perm: PermissionClass, reason: str
    ) -> PermissionRequest:
        req = PermissionRequest(session_id=session_id, permission=perm, reason=reason)
        self._pending[req.id] = (session_id, task_id, req)
        self._events[req.id] = asyncio.Event()
        return req

    async def wait_for_decision(self, request_id: str) -> bool:
        """Blocks the orchestrator step until the client POSTs a decision."""
        event = self._events.get(request_id)
        if event is None:
            raise KeyError(f"Unknown permission request {request_id}")
        await event.wait()
        return self._decisions.get(request_id, False)

    def resolve(self, decision: PermissionDecision, remember_for_session: bool = True) -> None:
        entry = self._pending.get(decision.request_id)
        if entry is None:
            raise KeyError(f"Unknown or already-resolved request {decision.request_id}")
        session_id, task_id, req = entry
        self._decisions[decision.request_id] = decision.granted
        if decision.granted:
            self._task_grants.setdefault(task_id, set()).add(req.permission)
            if remember_for_session:
                self._session_grants.setdefault(session_id, set()).add(req.permission)
        self._events[decision.request_id].set()
        del self._pending[decision.request_id]

    def pending_for_task(self, task_id: str) -> Optional[PermissionRequest]:
        for _, t_id, req in self._pending.values():
            if t_id == task_id:
                return req
        return None
