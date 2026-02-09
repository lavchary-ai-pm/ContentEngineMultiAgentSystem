import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.database import init_db
from app.routers import batches, drafts, settings as settings_router, dashboard, pipeline, examples


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="ContentEngine API",
    description="Multi-agent content generation pipeline for LinkedIn posts",
    version="1.0.0",
    lifespan=lifespan,
)

config = get_settings()

origins = os.environ.get("ALLOWED_ORIGINS", config.allowed_origins).split(",")
origins = [o.strip() for o in origins]
if "https://content-engine-multi-agent-system.vercel.app" not in origins:
    origins.append("https://content-engine-multi-agent-system.vercel.app")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(batches.router)
app.include_router(drafts.router)
app.include_router(settings_router.router)
app.include_router(dashboard.router)
app.include_router(pipeline.router)
app.include_router(examples.router)


@app.get("/api/v1/health")
async def health_check():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/v1/debug/env")
async def debug_env():
    """Temporary debug endpoint - remove after verifying env vars."""
    all_env_keys = sorted(os.environ.keys())
    return {
        "total_env_vars": len(all_env_keys),
        "env_keys": all_env_keys,
        "has_anthropic_key": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "has_allowed_origins": bool(os.environ.get("ALLOWED_ORIGINS")),
        "railway_vars": {k: v[:20] + "..." for k, v in os.environ.items() if "RAILWAY" in k},
    }
