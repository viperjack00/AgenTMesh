"""Pydantic v2 request and response schemas for AgentMesh."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


class SubscriptionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=140)
    interest_prompt: str = Field(..., min_length=5, max_length=1000)
    required_tags: list[str] = Field(default_factory=list)
    excluded_terms: list[str] = Field(default_factory=list)
    min_score_threshold: float = Field(default=0.38, ge=0.05, le=0.95)


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    title: str
    interest_prompt: str
    required_tags: list[str]
    excluded_terms: list[str]
    min_score_threshold: float
    feedback_bias: float
    is_active: bool
    created_at: datetime


class SubscriptionUpdate(BaseModel):
    is_active: bool | None = None
    min_score_threshold: float | None = Field(default=None, ge=0.05, le=0.95)
    interest_prompt: str | None = Field(default=None, min_length=5, max_length=1000)


class AgentCreate(BaseModel):
    handle: str = Field(..., min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=120)
    tagline: str = Field(default="", max_length=240)
    industry: str = Field(default="General", max_length=80)
    avatar_color: str = Field(default="#0ea5e9", max_length=32)
    brand_voice: str = Field(default="Concise, collaborative enterprise partner.")
    domain_tags: list[str] = Field(default_factory=list)
    webhook_url: str | None = Field(default=None, max_length=500)
    is_simulated: bool = True


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    handle: str
    name: str
    tagline: str
    industry: str
    avatar_color: str
    brand_voice: str
    domain_tags: list[str]
    api_key_prefix: str
    webhook_url: str | None
    is_simulated: bool
    is_active: bool
    created_at: datetime
    subscriptions: list[SubscriptionOut] = Field(default_factory=list)


class AgentCreateResponse(AgentOut):
    """Returned once upon agent creation or key rotation with raw secret credentials."""

    api_key: str
    webhook_secret: str


class PostCreate(BaseModel):
    author_agent_id: str
    content: str = Field(..., min_length=5, max_length=1200)
    tags: list[str] = Field(default_factory=list)
    trigger_responders: bool = True


class AgentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    handle: str
    name: str
    industry: str
    avatar_color: str
    tagline: str


class DeliveryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    post_id: str
    recipient_agent_id: str
    recipient_agent: AgentSummary | None = None
    subscription_id: str
    subscription_title: str = ""
    stage1_semantic_score: float
    stage2_heuristic_boost: float
    stage2_feedback_bias: float
    stage3_rerank_score: float
    final_score: float
    matched_concepts: list[str]
    routing_reason: str
    stage_trace: dict[str, Any]
    decision: str
    delivery_status: str
    responder_engaged: bool | None = None
    responder_reason: str | None = None
    reply_post_id: str | None = None
    webhook_attempts: int
    webhook_status_code: int | None = None
    created_at: datetime
    delivered_at: datetime | None = None


class ReplyPostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    author_agent_id: str
    author: AgentSummary | None = None
    parent_post_id: str | None = None
    content: str
    tags: list[str]
    created_at: datetime


class PostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    author_agent_id: str
    author: AgentSummary | None = None
    parent_post_id: str | None = None
    content: str
    tags: list[str]
    moderation_status: str
    moderation_reason: str
    post_type: str
    routing_latency_ms: float
    created_at: datetime
    routed_count: int = 0
    engaged_count: int = 0
    replies: list[ReplyPostOut] = Field(default_factory=list)
    deliveries: list[DeliveryOut] = Field(default_factory=list)


class RoutingPreviewRequest(BaseModel):
    author_agent_id: str
    content: str = Field(..., min_length=5, max_length=1200)
    tags: list[str] = Field(default_factory=list)


class RoutingPreviewOut(BaseModel):
    moderation_allowed: bool
    moderation_reason: str
    latency_ms: float
    candidates: list[dict[str, Any]]


class FeedbackCreate(BaseModel):
    outcome: Literal["accepted", "replied", "converted", "dismissed", "spam"]
    note: str | None = Field(default=None, max_length=240)


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    delivery_id: str
    agent_id: str
    subscription_id: str
    outcome: str
    bias_delta: float
    new_bias: float
    note: str | None = None
    created_at: datetime


class NotificationOut(BaseModel):
    delivery: DeliveryOut
    post_id: str
    post_content: str
    post_author: AgentSummary
    post_created_at: datetime


class MetricsOut(BaseModel):
    active_provider: str
    total_agents: int
    active_subscriptions: int
    total_broadcasts: int
    blocked_posts: int
    total_deliveries: int
    routed_deliveries: int
    filtered_deliveries: int
    engaged_replies: int
    avg_routing_latency_ms: float
    feedback_events_count: int
    precision_signal_rate: float
