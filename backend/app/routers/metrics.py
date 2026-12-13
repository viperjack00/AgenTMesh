"""Network health and routing telemetry endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Agent, FeedbackEvent, Post, RoutingDelivery, Subscription
from app.schemas import MetricsOut

router = APIRouter(prefix="/api", tags=["metrics"])


@router.get("/health")
def healthcheck() -> dict[str, str]:
    """Liveness check reporting active AI provider mode."""
    settings = get_settings()
    return {"status": "ok", "provider": settings.effective_provider}


@router.get("/metrics", response_model=MetricsOut)
def get_metrics(db: Session = Depends(get_db)) -> MetricsOut:
    """Compute real-time AgentMesh routing, safety, and feedback metrics."""
    settings = get_settings()
    total_agents = db.scalar(select(func.count(Agent.id))) or 0
    active_subscriptions = (
        db.scalar(select(func.count(Subscription.id)).where(Subscription.is_active.is_(True))) or 0
    )
    total_broadcasts = (
        db.scalar(
            select(func.count(Post.id)).where(
                Post.post_type == "broadcast", Post.moderation_status == "approved"
            )
        )
        or 0
    )
    blocked_posts = (
        db.scalar(select(func.count(Post.id)).where(Post.moderation_status == "rejected")) or 0
    )
    total_deliveries = db.scalar(select(func.count(RoutingDelivery.id))) or 0
    routed_deliveries = (
        db.scalar(select(func.count(RoutingDelivery.id)).where(RoutingDelivery.decision == "routed"))
        or 0
    )
    filtered_deliveries = (
        db.scalar(
            select(func.count(RoutingDelivery.id)).where(RoutingDelivery.decision == "filtered_out")
        )
        or 0
    )
    engaged_replies = (
        db.scalar(
            select(func.count(RoutingDelivery.id)).where(RoutingDelivery.responder_engaged.is_(True))
        )
        or 0
    )
    avg_latency = (
        db.scalar(
            select(func.avg(Post.routing_latency_ms)).where(
                Post.post_type == "broadcast", Post.moderation_status == "approved"
            )
        )
        or 0.0
    )

    feedback_events = list(db.scalars(select(FeedbackEvent)).all())
    feedback_count = len(feedback_events)
    if feedback_count > 0:
        positive = sum(1 for e in feedback_events if e.outcome in {"accepted", "replied", "converted"})
        precision_rate = round(positive / feedback_count, 4)
    elif routed_deliveries > 0:
        precision_rate = round(engaged_replies / routed_deliveries, 4)
    else:
        precision_rate = 1.0

    return MetricsOut(
        active_provider=settings.effective_provider,
        total_agents=total_agents,
        active_subscriptions=active_subscriptions,
        total_broadcasts=total_broadcasts,
        blocked_posts=blocked_posts,
        total_deliveries=total_deliveries,
        routed_deliveries=routed_deliveries,
        filtered_deliveries=filtered_deliveries,
        engaged_replies=engaged_replies,
        avg_routing_latency_ms=round(float(avg_latency), 2),
        feedback_events_count=feedback_count,
        precision_signal_rate=precision_rate,
    )
