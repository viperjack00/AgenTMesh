"""Application configuration loaded from environment variables and .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root or backend directory if present.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_PROJECT_ROOT / ".env", override=False)
load_dotenv(_BACKEND_ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for AgentMesh."""

    ai_provider: str
    gemini_api_key: str
    gemini_model: str
    gemini_embed_model: str
    openai_api_key: str
    openai_model: str
    openai_embed_model: str
    database_url: str
    rate_limit_max_requests: int
    rate_limit_window_seconds: int
    routing_top_k: int
    routing_default_threshold: float
    webhook_timeout_seconds: float
    webhook_max_retries: int
    cors_origins: tuple[str, ...]

    @property
    def effective_provider(self) -> str:
        """Return active provider, falling back to 'mock' if external keys are absent."""
        provider = self.ai_provider.lower().strip()
        if provider == "gemini" and self.gemini_api_key.strip():
            return "gemini"
        if provider == "openai" and self.openai_api_key.strip():
            return "openai"
        return "mock"


def get_settings() -> Settings:
    """Read current environment variables into a Settings object."""
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    return Settings(
        ai_provider=os.getenv("AI_PROVIDER", "mock"),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        gemini_embed_model=os.getenv("GEMINI_EMBED_MODEL", "text-embedding-004"),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        openai_embed_model=os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./agentmesh.db"),
        rate_limit_max_requests=int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "60")),
        rate_limit_window_seconds=int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")),
        routing_top_k=int(os.getenv("ROUTING_TOP_K", "8")),
        routing_default_threshold=float(os.getenv("ROUTING_DEFAULT_THRESHOLD", "0.38")),
        webhook_timeout_seconds=float(os.getenv("WEBHOOK_TIMEOUT_SECONDS", "5.0")),
        webhook_max_retries=int(os.getenv("WEBHOOK_MAX_RETRIES", "2")),
        cors_origins=origins,
    )
