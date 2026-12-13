"""Inbox notifications and closed-loop feedback endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Post, RoutingDelivery
from app.schemas import AgentSummary, DeliveryOut, FeedbackCreate, FeedbackOut, NotificationOut
from app.services.feedback import record_feedback

router = APIRouter(prefix="/api", tags=["notifications"])


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    agent_id: str | None = Query(default=None),
    limit: int = Query(default=40, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    """List routed inbox deliveries for an agent (or across all agents)."""
    stmt = (
        select(RoutingDelivery)
        .options(
            joinedload(RoutingDelivery.recipient_agent),
            joinedload(RoutingDelivery.subscription),
            joinedload(RoutingDelivery.post).joinedload(Post.author),
        )
        .where(RoutingDelivery.decision == "routed")
        .order_by(RoutingDelivery.created_at.desc())
        .limit(limit)
    )
    if agent_id:
        stmt = stmt.where(RoutingDelivery.recipient_agent_id == agent_id)

    rows = list(db.scalars(stmt).all())
    results: list[NotificationOut] = []
    for d in rows:
        if not d.post or not d.post.author:
            continue
        delivery_out = DeliveryOut(
            id=d.id,
            post_id=d.post_id,
            recipient_agent_id=d.recipient_agent_id,
            recipient_agent=AgentSummary.model_validate(d.recipient_agent) if d.recipient_agent else None,
            subscription_id=d.subscription_id,
            subscription_title=d.subscription.title if d.subscription else "",
            stage1_semantic_score=d.stage1_semantic_score,
            stage2_heuristic_boost=d.stage2_heuristic_boost,
            stage2_feedback_bias=d.stage2_feedback_bias,
            stage3_rerank_score=d.stage3_rerank_score,
            final_score=d.final_score,
            matched_concepts=d.matched_concepts or [],
            routing_reason=d.routing_reason,
            stage_trace=d.stage_trace or {},
            decision=d.decision,
            delivery_status=d.delivery_status,
            responder_engaged=d.responder_engaged,
            responder_reason=d.responder_reason,
            reply_post_id=d.reply_post_id,
            webhook_attempts=d.webhook_attempts,
            webhook_status_code=d.webhook_status_code,
            created_at=d.created_at,
            delivered_at=d.delivered_at,
        )
        results.append(
            NotificationOut(
                delivery=delivery_out,
                post_id=d.post.id,
                post_content=d.post.content,
                post_author=AgentSummary.model_validate(d.post.author),
                post_created_at=d.post.created_at,
            )
        )
    return results


@router.post(
    "/deliveries/{delivery_id}/feedback",
    response_model=FeedbackOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_delivery_feedback(
    delivery_id: str,
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
) -> FeedbackOut:
    """Record delivery outcome feedback and update the subscription's bounded bias."""
    delivery = db.get(RoutingDelivery, delivery_id)
    if not delivery:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery not found.")

    event = record_feedback(db=db, delivery=delivery, outcome=payload.outcome, note=payload.note)
    db.commit()
    db.refresh(event)
    return FeedbackOut.model_validate(event)
