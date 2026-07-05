from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.agent_routes import router

app = FastAPI(title="KISU Agent")

app.add_middleware(
    CORSMiddleware,
    # Replace with your actual Vercel frontend URL(s) before going to production.
    allow_origins=["http://localhost:5173", "https://your-app.vercel.app"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "ok"}
