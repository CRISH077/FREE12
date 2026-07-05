"""The KISU agent loop.

Call `Orchestrator.run_task(...)` from a background asyncio task as soon as a
user message arrives. It publishes ProgressEvents as it goes (subscribe via
the SSE route) and pauses only at genuine permission boundaries — never
between steps that don't need one.
"""
from __future__ import annotations

import uuid
from typing import Any, Callable, Optional

from .models import (
    Plan,
    PlanStep,
    ProgressEvent,
    StepStatus,
    ToolResult,
)
from .permissions import PermissionGate
from .progress import progress_bus
from .tools.base import registry

MAX_RETRIES = 1

# A planner is any async callable that turns (goal, context) into a Plan.
# In production this wraps your LLM call using SYSTEM_PROMPT.md + tool schemas.
Planner = Callable[[str, dict[str, Any]], "asyncio.Future[Plan]"]
Synthesizer = Callable[[Plan, dict[str, Any]], "asyncio.Future[str]"]


class Orchestrator:
    def __init__(self, permission_gate: PermissionGate, planner: Planner, synthesizer: Synthesizer):
        self.permissions = permission_gate
        self.planner = planner
        self.synthesizer = synthesizer

    async def run_task(self, session_id: str, goal: str, context: Optional[dict] = None) -> None:
        context = context or {}
        task_id = f"task_{uuid.uuid4().hex[:12]}"

        await self._emit(session_id, "plan_update", {"status": "understanding"})
        plan = await self.planner(goal, context)
        await self._emit(session_id, "plan_update", {"plan": plan.model_dump()})

        for step in plan.steps:
            ok = await self._prepare_permission(session_id, task_id, plan, step)
            if not ok:
                step.status = StepStatus.SKIPPED
                await self._emit_step(session_id, plan, step)
                continue

            step.status = StepStatus.ACTIVE
            await self._emit_step(session_id, plan, step)

            result = await self._execute_with_retry(step, context)

            if result.ok:
                step.status = StepStatus.DONE
                context[f"result:{step.id}"] = result.data
            else:
                step.status = StepStatus.FAILED
                step.error = result.error
                await self._emit(
                    session_id,
                    "error",
                    {"step_id": step.id, "message": result.error, "recoverable": True},
                )
            await self._emit_step(session_id, plan, step)

        final_message = await self.synthesizer(plan, context)
        await self._emit(session_id, "result", {"message": final_message, "plan": plan.model_dump()})

    async def _prepare_permission(
        self, session_id: str, task_id: str, plan: Plan, step: PlanStep
    ) -> bool:
        """Returns True if the step is clear to run (no permission needed, or
        already granted). Pauses on a fresh permission_request otherwise."""
        if step.permission is None:
            return True
        if self.permissions.has_permission(session_id, task_id, step.permission):
            return True

        req = self.permissions.create_request(
            session_id, task_id, step.permission, reason=step.label
        )
        await self._emit(session_id, "permission_request", req.model_dump())
        granted = await self.permissions.wait_for_decision(req.id)
        return granted

    async def _execute_with_retry(self, step: PlanStep, context: dict[str, Any]) -> ToolResult:
        if step.tool is None:
            return ToolResult(ok=True, data=None)  # pure reasoning step, nothing to call

        tool = registry.get(step.tool)
        result = await tool.run(**context.get(f"args:{step.id}", {}))

        while not result.ok and step.retries < MAX_RETRIES:
            step.retries += 1
            result = await tool.run(**context.get(f"args:{step.id}", {}))

        if not result.ok and tool.fallback and tool.fallback in registry:
            fallback_tool = registry.get(tool.fallback)
            result = await fallback_tool.run(**context.get(f"args:{step.id}", {}))

        return result

    async def _emit_step(self, session_id: str, plan: Plan, step: PlanStep) -> None:
        await self._emit(
            session_id,
            "step_update",
            {"plan_id": plan.id, "step": step.model_dump()},
        )

    async def _emit(self, session_id: str, event_type: str, payload: dict[str, Any]) -> None:
        await progress_bus.publish(ProgressEvent(session_id=session_id, type=event_type, payload=payload))
