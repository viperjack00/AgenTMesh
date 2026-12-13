"""Pluggable AI provider abstractions and factory."""

from app.config import get_settings
from app.providers.base import AIProvider
from app.providers.llm_provider import GeminiProvider, OpenAIProvider
from app.providers.mock_provider import MockProvider


def get_ai_provider() -> AIProvider:
    """Instantiate the configured AI provider, falling back to MockProvider offline."""
    settings = get_settings()
    effective = settings.effective_provider
    if effective == "gemini":
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            embed_model=settings.gemini_embed_model,
        )
    if effective == "openai":
        return OpenAIProvider(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            embed_model=settings.openai_embed_model,
        )
    return MockProvider()


__all__ = ["AIProvider", "MockProvider", "GeminiProvider", "OpenAIProvider", "get_ai_provider"]
