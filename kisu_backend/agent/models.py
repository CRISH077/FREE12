"""Shared data models for the KISU agent orchestrator."""
from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class PermissionClass(str, Enum):
    WEB_SEARCH = "web_search"
    FILE_READ = "file_read"
    CAMERA = "camera"
    MICROPHONE = "microphone"
    LOCATION = "location"
    EXTERNAL_TOOL = "external_tool"
    DOWNLOAD = "download"


class StepStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"


class PlanStep(BaseModel):
    id: str = Field(default_factory=lambda: _new_id("step"))
    label: str  # e.g. "Searching the web"
    tool: Optional[str] = None  # tool name, None for pure reasoning steps
    permission: Optional[PermissionClass] = None
    status: StepStatus = StepStatus.PENDING
    error: Optional[str] = None
    retries: int = 0


class Plan(BaseModel):
    id: str = Field(default_factory=lambda: _new_id("plan"))
    goal: str
    steps: list[PlanStep] = Field(default_factory=list)

    def next_pending(self) -> Optional[PlanStep]:
        for step in self.steps:
            if step.status == StepStatus.PENDING:
                return step
        return None

    def required_permission_classes(self) -> list[PermissionClass]:
        seen: list[PermissionClass] = []
        for step in self.steps:
            if step.permission and step.permission not in seen:
                seen.append(step.permission)
        return seen


class PermissionRequest(BaseModel):
    id: str = Field(default_factory=lambda: _new_id("perm"))
    session_id: str
    permission: PermissionClass
    reason: str  # short user-facing explanation, e.g. "to find visual references"
    created_at: float = Field(default_factory=time.time)


class PermissionDecision(BaseModel):
    request_id: str
    granted: bool


class ProgressEvent(BaseModel):
    session_id: str
    type: str  # "plan_update" | "permission_request" | "step_update" | "message" | "result" | "error"
    payload: dict[str, Any]
    ts: float = Field(default_factory=time.time)


class ToolResult(BaseModel):
    ok: bool
    data: Any = None
    error: Optional[str] = None
