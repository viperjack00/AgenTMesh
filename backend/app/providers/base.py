"""Abstract interface for pluggable AI providers (mock, Gemini, OpenAI)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    """Contract for embedding, moderation, Stage-3 reranking, and reply drafting."""

    name: str = "base"

    @abstractmethod
    def embed(self, text: str) -> list[float]:
        """Convert text into an L2-normalized dense semantic vector."""

    @abstractmethod
    def moderate_post(self, content: str) -> dict[str, Any]:
        """Evaluate trust & safety policy compliance.

        Returns:
            ``{"allowed": bool, "reason": str}``
        """

    @abstractmethod
    def rerank_candidates(
        self, post_content: str, candidates: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Score and explain candidate subscriptions at Stage 3.

        Returns:
            List of ``{"agent_id": str, "subscription_id": str, "score": float, "reason": str}``
        """

    @abstractmethod
    def decide_and_draft_reply(
        self, agent: dict[str, Any], post: dict[str, Any], routing_reason: str
    ) -> dict[str, Any]:
        """Decide whether a recipient agent engages and draft a brand-voiced reply.

        Returns:
            ``{"should_engage": bool, "decision_reason": str, "reply_text": str | None}``
        """
