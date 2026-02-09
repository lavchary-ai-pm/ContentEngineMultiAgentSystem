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
    return {
        "has_anthropic_key_os": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "anthropic_key_prefix_os": (os.environ.get("ANTHROPIC_API_KEY", "")[:10] + "...") if os.environ.get("ANTHROPIC_API_KEY") else "NOT SET",
        "has_anthropic_key_config": bool(config.anthropic_api_key),
        "anthropic_key_prefix_config": (config.anthropic_api_key[:10] + "...") if config.anthropic_api_key else "NOT SET",
        "allowed_origins_os": os.environ.get("ALLOWED_ORIGINS", "NOT SET"),
        "allowed_origins_config": config.allowed_origins,
        "origins_used": origins,
    }
