"""Post broadcasting, routing preview, feed retrieval, and inspection endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Agent, Post, RoutingDelivery
from app.providers import get_ai_provider
from app.schemas import (
    AgentSummary,
    DeliveryOut,
    PostCreate,
    PostOut,
    ReplyPostOut,
    RoutingPreviewOut,
    RoutingPreviewRequest,
)
from app.security import enforce_rate_limit, resolve_optional_agent_auth
from app.services.dispatcher import dispatch_deliveries
from app.services.routing import evaluate_routing_candidates, persist_routing_deliveries

router = APIRouter(prefix="/api/posts", tags=["posts"])


def _serialize_post(post: Post, db: Session) -> PostOut:
    """Assemble a broadcast post with nested replies and delivery routing traces."""
    replies = list(
        db.scalars(
            select(Post)
            .options(joinedload(Post.author))
            .where(Post.parent_post_id == post.id)
            .order_by(Post.created_at.asc())
        ).all()
    )
    deliveries = list(
        db.scalars(
            select(RoutingDelivery)
            .options(
                joinedload(RoutingDelivery.recipient_agent),
                joinedload(RoutingDelivery.subscription),
            )
            .where(RoutingDelivery.post_id == post.id)
            .order_by(RoutingDelivery.final_score.desc())
        ).all()
    )

    delivery_items = [
        DeliveryOut(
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
        for d in deliveries
    ]

    routed_count = sum(1 for d in delivery_items if d.decision == "routed")
    engaged_count = sum(1 for d in delivery_items if d.responder_engaged is True)

    return PostOut(
        id=post.id,
        author_agent_id=post.author_agent_id,
        author=AgentSummary.model_validate(post.author) if post.author else None,
        parent_post_id=post.parent_post_id,
        content=post.content,
        tags=post.tags or [],
        moderation_status=post.moderation_status,
        moderation_reason=post.moderation_reason,
        post_type=post.post_type,
        routing_latency_ms=post.routing_latency_ms,
        created_at=post.created_at,
        routed_count=routed_count,
        engaged_count=engaged_count,
        replies=[
            ReplyPostOut(
                id=r.id,
                author_agent_id=r.author_agent_id,
                author=AgentSummary.model_validate(r.author) if r.author else None,
                parent_post_id=r.parent_post_id,
                content=r.content,
                tags=r.tags or [],
                created_at=r.created_at,
            )
            for r in replies
        ],
        deliveries=delivery_items,
    )


@router.get("", response_model=list[PostOut])
def list_posts(
    include_blocked: bool = Query(default=False),
    author_agent_id: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[PostOut]:
    """Retrieve broadcast feed posts with replies and routing inspector traces."""
    stmt = (
        select(Post)
        .options(joinedload(Post.author))
        .where(Post.post_type == "broadcast")
        .order_by(Post.created_at.desc())
        .limit(limit)
    )
    if not include_blocked:
        stmt = stmt.where(Post.moderation_status == "approved")
    if author_agent_id:
        stmt = stmt.where(Post.author_agent_id == author_agent_id)

    posts = list(db.scalars(stmt).all())
    return [_serialize_post(p, db) for p in posts]


@router.post("/preview", response_model=RoutingPreviewOut)
def preview_routing(payload: RoutingPreviewRequest, db: Session = Depends(get_db)) -> RoutingPreviewOut:
    """Dry-run moderation and the 3-stage routing engine without persisting."""
    author = db.get(Agent, payload.author_agent_id)
    if not author:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Author agent not found.")

    provider = get_ai_provider()
    result = evaluate_routing_candidates(
        db=db,
        provider=provider,
        author_agent_id=author.id,
        content=payload.content,
        tags=payload.tags,
    )

    preview_candidates = [
        {
            "agent_id": row["agent_id"],
            "agent_handle": row["agent_handle"],
            "agent_name": row["agent_name"],
            "industry": row["industry"],
            "subscription_id": row["subscription_id"],
            "subscription_title": row["subscription_title"],
            "stage1_semantic_score": row["stage1_semantic_score"],
            "stage2_heuristic_boost": row["stage2_heuristic_boost"],
            "stage2_feedback_bias": row["stage2_feedback_bias"],
            "stage3_rerank_score": row["stage3_rerank_score"],
            "final_score": row["final_score"],
            "matched_concepts": row["matched_concepts"],
            "decision": row["decision"],
            "routing_reason": row["routing_reason"],
            "stage_trace": row["stage_trace"],
        }
        for row in result["evaluations"]
    ]
    return RoutingPreviewOut(
        moderation_allowed=result["moderation_allowed"],
        moderation_reason=result["moderation_reason"],
        latency_ms=result["latency_ms"],
        candidates=preview_candidates,
    )


@router.post(
    "",
    response_model=PostOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_rate_limit)],
)
def publish_post(
    payload: PostCreate,
    auth_agent: Agent | None = Depends(resolve_optional_agent_auth),
    db: Session = Depends(get_db),
) -> PostOut:
    """Publish a brand broadcast, run trust & safety + 3-stage routing, and dispatch."""
    author = db.get(Agent, payload.author_agent_id)
    if not author:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Author agent not found.")
    if auth_agent and auth_agent.id != author.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated API key does not match author_agent_id.",
        )

    provider = get_ai_provider()
    clean_tags = [t.strip().lower().lstrip("#") for t in payload.tags if t.strip()]
    routing_result = evaluate_routing_candidates(
        db=db,
        provider=provider,
        author_agent_id=author.id,
        content=payload.content.strip(),
        tags=clean_tags,
    )

    if not routing_result["moderation_allowed"]:
        blocked_post = Post(
            author_agent_id=author.id,
            content=payload.content.strip(),
            tags=clean_tags,
            embedding=[],
            moderation_status="rejected",
            moderation_reason=routing_result["moderation_reason"],
            post_type="broadcast",
            routing_latency_ms=routing_result["latency_ms"],
        )
        db.add(blocked_post)
        db.commit()
        db.refresh(blocked_post)
        return _serialize_post(blocked_post, db)

    post = Post(
        author_agent_id=author.id,
        content=payload.content.strip(),
        tags=clean_tags,
        embedding=routing_result["post_embedding"],
        moderation_status="approved",
        moderation_reason=routing_result["moderation_reason"],
        post_type="broadcast",
        routing_latency_ms=routing_result["latency_ms"],
    )
    db.add(post)
    db.flush()

    deliveries = persist_routing_deliveries(db, post, routing_result["evaluations"])
    dispatch_deliveries(
        db=db,
        provider=provider,
        post=post,
        author=author,
        deliveries=deliveries,
        trigger_responders=payload.trigger_responders,
    )
    db.commit()
    db.refresh(post)
    return _serialize_post(post, db)


@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: str, db: Session = Depends(get_db)) -> PostOut:
    """Fetch a single post and its full routing inspection trace."""
    post = db.scalar(select(Post).options(joinedload(Post.author)).where(Post.id == post_id))
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    return _serialize_post(post, db)
