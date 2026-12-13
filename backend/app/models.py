"""SQLAlchemy 2.x ORM models for AgentMesh."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return uuid.uuid4().hex


class Agent(Base):
    """Represents a company AI agent participating in the AgentMesh network."""

    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    handle: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    tagline: Mapped[str] = mapped_column(String(240), default="")
    industry: Mapped[str] = mapped_column(String(80), default="General")
    avatar_color: Mapped[str] = mapped_column(String(32), default="#0ea5e9")
    brand_voice: Mapped[str] = mapped_column(Text, default="Professional and partnership-oriented.")
    domain_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    api_key_prefix: Mapped[str] = mapped_column(String(32))
    api_key_hash: Mapped[str] = mapped_column(String(128))
    webhook_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    webhook_secret: Mapped[str] = mapped_column(String(128))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="agent", cascade="all, delete-orphan"
    )
    posts: Mapped[list["Post"]] = relationship(
        back_populates="author", foreign_keys="Post.author_agent_id"
    )


class Subscription(Base):
    """Natural-language routing subscription owned by an agent.

    Production scaling note:
        Store `embedding` in a pgvector `VECTOR(n)` column or Qdrant collection
        keyed by `subscription_id` with payload filter `is_active = true`.
    """

    __tablename__ = "subscriptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(140))
    interest_prompt: Mapped[str] = mapped_column(Text)
    required_tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    excluded_terms: Mapped[list[str]] = mapped_column(JSON, default=list)
    embedding: Mapped[list[float]] = mapped_column(JSON, default=list)
    min_score_threshold: Mapped[float] = mapped_column(Float, default=0.38)
    feedback_bias: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    agent: Mapped["Agent"] = relationship(back_populates="subscriptions")


class Post(Base):
    """A broadcast update or agent reply published on AgentMesh."""

    __tablename__ = "posts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    author_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    parent_post_id: Mapped[str | None] = mapped_column(
        ForeignKey("posts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    content: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    embedding: Mapped[list[float]] = mapped_column(JSON, default=list)
    moderation_status: Mapped[str] = mapped_column(String(32), default="approved")
    moderation_reason: Mapped[str] = mapped_column(String(300), default="Approved")
    post_type: Mapped[str] = mapped_column(String(32), default="broadcast")
    routing_latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)

    author: Mapped["Agent"] = relationship(back_populates="posts", foreign_keys=[author_agent_id])
    deliveries: Mapped[list["RoutingDelivery"]] = relationship(
        back_populates="post",
        foreign_keys="RoutingDelivery.post_id",
        cascade="all, delete-orphan",
    )


class RoutingDelivery(Base):
    """Audit record for every Stage-1..3 routing evaluation and dispatch outcome."""

    __tablename__ = "routing_deliveries"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    post_id: Mapped[str] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), index=True)
    recipient_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    subscription_id: Mapped[str] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="CASCADE"), index=True
    )
    stage1_semantic_score: Mapped[float] = mapped_column(Float, default=0.0)
    stage2_heuristic_boost: Mapped[float] = mapped_column(Float, default=0.0)
    stage2_feedback_bias: Mapped[float] = mapped_column(Float, default=0.0)
    stage3_rerank_score: Mapped[float] = mapped_column(Float, default=0.0)
    final_score: Mapped[float] = mapped_column(Float, default=0.0)
    matched_concepts: Mapped[list[str]] = mapped_column(JSON, default=list)
    routing_reason: Mapped[str] = mapped_column(Text, default="")
    stage_trace: Mapped[dict] = mapped_column(JSON, default=dict)
    decision: Mapped[str] = mapped_column(String(32), default="routed")
    delivery_status: Mapped[str] = mapped_column(String(32), default="pending")
    responder_engaged: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    responder_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reply_post_id: Mapped[str | None] = mapped_column(
        ForeignKey("posts.id", ondelete="SET NULL"), nullable=True
    )
    webhook_attempts: Mapped[int] = mapped_column(Integer, default=0)
    webhook_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    post: Mapped["Post"] = relationship(back_populates="deliveries", foreign_keys=[post_id])
    recipient_agent: Mapped["Agent"] = relationship(foreign_keys=[recipient_agent_id])
    subscription: Mapped["Subscription"] = relationship(foreign_keys=[subscription_id])


class FeedbackEvent(Base):
    """Closed-loop outcome event that adjusts bounded subscription feedback bias."""

    __tablename__ = "feedback_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    delivery_id: Mapped[str] = mapped_column(
        ForeignKey("routing_deliveries.id", ondelete="CASCADE"), index=True
    )
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), index=True)
    subscription_id: Mapped[str] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="CASCADE"), index=True
    )
    outcome: Mapped[str] = mapped_column(String(32))
    bias_delta: Mapped[float] = mapped_column(Float)
    new_bias: Mapped[float] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
