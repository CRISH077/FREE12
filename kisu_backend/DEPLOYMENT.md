# Deploying KISU

## Short version

- **Frontend (React) → Vercel.** Works great, this is exactly what Vercel is for.
- **Backend (FastAPI agent) → NOT Vercel.** Deploy it to Railway, Render, or Fly.io
  instead, and point the frontend at that URL. Reasons below.

## Why the backend doesn't fit Vercel serverless

Vercel functions are stateless and short-lived — each request can hit a cold
instance, and the function is torn down right after it responds. This agent
needs the opposite:

1. **In-memory permission grants and progress queues** (`PermissionGate`,
   `ProgressBus`) live for the duration of a whole task. On Vercel, two
   requests in the same task can land on two different serverless instances
   that don't share memory — a permission granted on one won't be visible
   to the instance running the orchestrator.
2. **Background execution** — `run_task` keeps working after the HTTP
   response for `/agent/chat` returns. Vercel functions stop running once
   they respond; there's no persistent worker behind them.
3. **SSE streaming** (`/agent/stream/{session_id}`) needs a long-lived open
   connection. Vercel supports streaming responses but still caps execution
   duration (10s Hobby / up to 300s Pro with Fluid Compute) — too short for
   a task that waits on a human tapping Allow/Deny.

None of this is a Vercel limitation to complain about — it's the right
tradeoff for what Vercel is built for (stateless, bursty, request/response
workloads). This backend just isn't that shape.

## Recommended split deploy

### 1. Backend — Railway or Render (a real, always-on process)

```bash
cd krish_create
pip install fastapi uvicorn pydantic
```

Add a `main.py` that mounts the router:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.agent_routes import router

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-app.vercel.app"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
```

Railway: `railway init` → `railway up` (auto-detects `uvicorn main:app --host 0.0.0.0 --port $PORT`).
Render: New Web Service → Start Command `uvicorn main:app --host 0.0.0.0 --port $PORT`.

For more than one worker/instance, swap `PermissionGate` and `ProgressBus`'s
in-memory dicts for Redis (Upstash Redis works on both Railway/Render and
Vercel if you later want to move state there) — the interface is small
enough that it's a same-day change.

### 2. Frontend — Vercel

```bash
cd krish_create_frontend
vercel
```

Vercel auto-detects Vite. Set one environment variable in the Vercel
project settings:

```
VITE_KISU_API_URL = https://your-backend.up.railway.app
```

That's the only thing `src/lib/api.ts` and `useAgentSession.ts` need to
point at the real backend instead of `localhost:8000`.

## If you really want everything on Vercel

It's possible but changes the architecture: replace the SSE stream with a
polling endpoint (`GET /agent/status/{session_id}` returning the current
plan snapshot, called every 1-2s from the frontend) and move all state to
Upstash Redis so any serverless instance can read the latest snapshot. The
orchestrator's `run_task` would also need to run as a Vercel Cron / Upstash
QStash job rather than a background task, since nothing survives after the
response returns. Say the word and I'll build that version instead — it's a
different shape of the same package, not a small tweak.
