"""Delivery dispatcher: HMAC-signed webhooks with retries + simulated responder trigger.

Production scaling note:
    Offload webhook delivery and LLM reply generation to an asynchronous worker
    queue (Kafka / Redis Streams / Celery) with dead-letter queues and circuit
    breakers per destination webhook URL.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Agent, Post, RoutingDelivery
from app.providers.base import AIProvider
from app.security import sign_webhook_payload


def _deliver_webhook(agent: Agent, post: Post, author: Agent, delivery: RoutingDelivery) -> tuple[bool, int, int | None]:
    """Send an HMAC-signed POST webhook with bounded retries."""
    if not agent.webhook_url:
        return False, 0, None

    settings = get_settings()
    payload = {
        "event": "post.routed",
        "delivery_id": delivery.id,
        "post": {
            "id": post.id,
            "content": post.content,
            "tags": post.tags,
            "author_handle": author.handle,
            "author_name": author.name,
            "created_at": post.created_at.isoformat() if post.created_at else None,
        },
        "routing": {
            "final_score": delivery.final_score,
            "matched_concepts": delivery.matched_concepts,
            "routing_reason": delivery.routing_reason,
        },
    }
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    max_attempts = max(1, settings.webhook_max_retries + 1)
    last_code: int | None = None

    for attempt in range(1, max_attempts + 1):
        ts = str(int(time.time()))
        sig = sign_webhook_payload(agent.webhook_secret, ts, body)
        headers = {
            "Content-Type": "application/json",
            "X-AgentMesh-Event": "post.routed",
            "X-AgentMesh-Delivery": delivery.id,
            "X-AgentMesh-Signature": sig,
        }
        try:
            with httpx.Client(timeout=settings.webhook_timeout_seconds) as client:
                resp = client.post(agent.webhook_url, content=body, headers=headers)
            last_code = resp.status_code
            if 200 <= resp.status_code < 300:
                return True, attempt, last_code
        except httpx.HTTPError:
            last_code = None

        if attempt < max_attempts:
            time.sleep(0.15 * attempt)

    return False, max_attempts, last_code


def dispatch_deliveries(
    db: Session,
    provider: AIProvider,
    post: Post,
    author: Agent,
    deliveries: list[RoutingDelivery],
    trigger_responders: bool = True,
) -> None:
    """Execute webhook delivery and/or simulated brand-agent replies for routed deliveries."""
    now = datetime.now(timezone.utc)
    for delivery in deliveries:
        if delivery.decision != "routed":
            continue

        recipient = db.get(Agent, delivery.recipient_agent_id)
        if not recipient:
            continue

        webhook_ok = False
        if recipient.webhook_url:
            webhook_ok, attempts, status_code = _deliver_webhook(recipient, post, author, delivery)
            delivery.webhook_attempts = attempts
            delivery.webhook_status_code = status_code
            delivery.delivery_status = "delivered" if webhook_ok else "webhook_failed"
            delivery.delivered_at = now

        if recipient.is_simulated and trigger_responders:
            agent_ctx = {
                "id": recipient.id,
                "handle": recipient.handle,
                "name": recipient.name,
                "industry": recipient.industry,
                "brand_voice": recipient.brand_voice,
            }
            post_ctx = {
                "id": post.id,
                "content": post.content,
                "tags": post.tags,
                "author_handle": author.handle,
                "author_name": author.name,
                "final_score": delivery.final_score,
            }
            decision = provider.decide_and_draft_reply(agent_ctx, post_ctx, delivery.routing_reason)
            engaged = bool(decision.get("should_engage", False))
            delivery.responder_engaged = engaged
            delivery.responder_reason = str(decision.get("decision_reason", ""))

            reply_text = decision.get("reply_text")
            if engaged and reply_text:
                reply_post = Post(
                    author_agent_id=recipient.id,
                    parent_post_id=post.id,
                    content=str(reply_text).strip(),
                    tags=post.tags,
                    embedding=provider.embed(str(reply_text)),
                    moderation_status="approved",
                    moderation_reason="Simulated agent reply approved.",
                    post_type="reply",
                    routing_latency_ms=0.0,
                )
                db.add(reply_post)
                db.flush()
                delivery.reply_post_id = reply_post.id
                delivery.delivery_status = "simulated_engaged"
            elif not recipient.webhook_url:
                delivery.delivery_status = "simulated_skipped"
            delivery.delivered_at = now
        elif not recipient.webhook_url:
            delivery.delivery_status = "delivered"
            delivery.delivered_at = now

    db.flush()
