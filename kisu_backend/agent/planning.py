"""Turns a user goal into a Plan, and a completed Plan into a final message.

This is the one place that talks to the LLM for planning/synthesis. Swap the
`_call_llm` body for your actual Claude/API client. The rest of the
orchestrator never touches the model directly, which keeps retries,
permissions, and progress fully decoupled from prompting.
"""
from __future__ import annotations

from pathlib import Path

from .models import Plan, PermissionClass, PlanStep

SYSTEM_PROMPT = (Path(__file__).parent / "SYSTEM_PROMPT.md").read_text()


async def _call_llm(system: str, user: str) -> str:
    # Wire this to your model client (Anthropic API, self-hosted, etc).
    raise NotImplementedError("Connect this to your LLM provider.")


def _looks_like_image_request(goal: str) -> bool:
    keywords = ("image", "picture", "logo", "poster", "wallpaper", "illustration", "render")
    return any(k in goal.lower() for k in keywords)


async def planner(goal: str, context: dict) -> Plan:
    """Builds the step graph. For image requests this follows the
    research -> prompt-build -> generate sub-workflow from SYSTEM_PROMPT.md.
    For everything else, delegate the breakdown to the LLM directly.
    """
    if _looks_like_image_request(goal):
        return Plan(
            goal=goal,
            steps=[
                PlanStep(label="Understanding request"),
                PlanStep(label="Planning"),
                PlanStep(
                    label="Searching the web for references",
                    tool="web_search",
                    permission=PermissionClass.WEB_SEARCH,
                ),
                PlanStep(label="Reading sources"),
                PlanStep(label="Analyzing information"),
                PlanStep(label="Building prompt"),
                PlanStep(label="Generating image", tool="image_generator"),
                PlanStep(label="Finalizing"),
            ],
        )

    # General case: ask the LLM to produce the step breakdown as JSON matching
    # the Plan schema, using SYSTEM_PROMPT as the system message.
    raw = await _call_llm(SYSTEM_PROMPT, f"Goal: {goal}\nContext: {context}\nReturn a Plan as JSON.")
    return Plan.model_validate_json(raw)


async def synthesizer(plan: Plan, context: dict) -> str:
    done = [s for s in plan.steps if s.status == "done"]
    failed = [s for s in plan.steps if s.status == "failed"]
    summary_input = {
        "goal": plan.goal,
        "completed_steps": [s.label for s in done],
        "failed_steps": [{"label": s.label, "error": s.error} for s in failed],
        "results": {k: v for k, v in context.items() if k.startswith("result:")},
    }
    return await _call_llm(
        SYSTEM_PROMPT,
        f"Write a short (1-3 sentence) final message summarizing this completed task: {summary_input}",
    )
