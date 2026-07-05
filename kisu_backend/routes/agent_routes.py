from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from krish_create.agent.models import PermissionDecision
from krish_create.agent.orchestrator import Orchestrator
from krish_create.agent.permissions import PermissionGate
from krish_create.agent.progress import progress_bus

# --- wiring: replace these two with real LLM-backed implementations ---------
# planner(goal, context) -> Plan   : one LLM call using SYSTEM_PROMPT.md + tool schemas
# synthesizer(plan, context) -> str: one LLM call to write the final summary
from krish_create.agent.planning import planner, synthesizer  # your implementation

permission_gate = PermissionGate()
orchestrator = Orchestrator(permission_gate, planner, synthesizer)

router = APIRouter(prefix="/agent", tags=["agent"])


class ChatRequest(BaseModel):
    session_id: str
    message: str


@router.post("/chat")
async def start_task(req: ChatRequest, background_tasks: BackgroundTasks):
    """Kicks off planning + autonomous execution in the background.
    The client should already be subscribed to /agent/stream/{session_id}
    before (or immediately after) calling this."""
    background_tasks.add_task(orchestrator.run_task, req.session_id, req.message, {})
    return {"status": "started", "session_id": req.session_id}


@router.get("/stream/{session_id}")
async def stream_progress(session_id: str):
    """Server-Sent Events feed powering the Task Progress / permission panels."""
    queue = progress_bus.subscribe(session_id)

    async def event_generator():
        try:
            while True:
                event = await queue.get()
                yield f"event: {event.type}\ndata: {json.dumps(event.payload)}\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            progress_bus.unsubscribe(session_id, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/permission/decide")
async def decide_permission(decision: PermissionDecision, remember: bool = True):
    """Client calls this when the user taps Allow/Deny in the Permission panel."""
    try:
        permission_gate.resolve(decision, remember_for_session=remember)
    except KeyError:
        raise HTTPException(status_code=404, detail="Unknown or expired permission request")
    return {"status": "ok"}
