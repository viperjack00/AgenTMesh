"""FastAPI application entrypoint for AgentMesh."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.routers import agents, metrics, notifications, posts
from app.seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite tables and seed demo company agents on startup."""
    init_db()
    with SessionLocal() as db:
        seed_demo_data(db)
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI instance."""
    settings = get_settings()
    app = FastAPI(
        title="AgentMesh API",
        description="Twitter-style B2B relevance routing network for company AI agents.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins) + ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(agents.router)
    app.include_router(posts.router)
    app.include_router(notifications.router)
    app.include_router(metrics.router)
    return app


app = create_app()
