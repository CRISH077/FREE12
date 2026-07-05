# KISU Agent — Autonomous Workflow Module

Production-shaped implementation of the plan → permission → auto-execute →
deliver loop, split into two packages:

```
krish_create/            Python / FastAPI backend (the agent itself)
├── agent/
│   ├── SYSTEM_PROMPT.md      Policy the planning LLM follows
│   ├── models.py             Plan / PlanStep / PermissionRequest / ProgressEvent
│   ├── permissions.py        Per-class grant store (web_search, camera, ...)
│   ├── progress.py           SSE pub/sub for live progress
│   ├── orchestrator.py       The loop: plan → gate once → execute → retry/fallback
│   ├── planning.py           LLM wiring (planner + synthesizer) — stubbed
│   └── tools/                web_search, image_generator, file_analyzer, base
└── routes/
    └── agent_routes.py       POST /agent/chat, GET /agent/stream/{id}, POST /agent/permission/decide

krish_create_frontend/   React + TypeScript UI (production build tooling)
└── src/
    ├── lib/
    │   ├── types.ts           Mirrors the backend models exactly
    │   ├── api.ts             fetch() wrappers for chat/permission endpoints
    │   └── useAgentSession.ts EventSource hook: owns plan/permission/result state
    ├── components/
    │   ├── ProgressPanel.tsx  Live step list (pending/active/done/failed)
    │   ├── PermissionPanel.tsx  Allow/Deny prompt, one per permission class
    │   └── KisuAgent.tsx      Composer + both panels + result, wired end to end
    └── styles/kisu.css        Brand tokens: #7C3AED accent, near-black surfaces
```

## Backend setup

```bash
cd krish_create
pip install fastapi uvicorn pydantic
# wire the three NotImplementedError stubs to real providers:
#   agent/planning.py     _call_llm      -> your Claude/API client
#   agent/tools/web_search.py     _search    -> your search provider
#   agent/tools/image_generator.py _generate -> your image model
#   agent/tools/file_analyzer.py  _analyze   -> pdf/docx/xlsx parsing
uvicorn routes.agent_routes:router --reload   # or mount `router` on your existing app
```

## Frontend setup

```bash
cd krish_create_frontend
npm install
npm run dev
```

Use it in any React app:

```tsx
import { KisuAgent } from "@krish-create/kisu-agent-ui";

<KisuAgent sessionId={currentSessionId} />
```

Set `VITE_KISU_API_URL` if the backend isn't on `localhost:8000`.

## How a request flows end to end

1. User types a message → `send()` calls `POST /agent/chat`.
2. Backend's `planner()` builds a `Plan` (image requests get the research →
   prompt-build → generate sub-workflow baked in; everything else goes
   through the LLM using `SYSTEM_PROMPT.md`).
3. Every plan/step update streams over SSE; `ProgressPanel` re-renders live.
4. First step needing a new permission class pauses the loop and emits
   `permission_request`; `PermissionPanel` shows Allow/Deny.
5. Tapping Allow calls `POST /agent/permission/decide` → the orchestrator
   resumes and runs every remaining step needing that same class
   automatically, no further prompts.
6. Final `result` event carries the summary message; errors surface inline
   without ever silently stopping the task.

## Not yet wired (by design — swap in your real infra)

- `PermissionGate` and `ProgressBus` are in-memory — move to Redis for
  multi-worker deployments.
- `_call_llm`, `_search`, `_generate`, `_analyze` are stubs — three or four
  small functions are all that's left before this is live.
