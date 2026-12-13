"""Closed-loop feedback service updating bounded per-subscription relevance bias."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import FeedbackEvent, RoutingDelivery, Subscription

OUTCOME_DELTAS: dict[str, float] = {
    "converted": 0.05,
    "replied": 0.03,
    "accepted": 0.02,
    "dismissed": -0.03,
    "spam": -0.06,
}

MIN_BIAS = -0.15
MAX_BIAS = 0.15


def record_feedback(
    db: Session,
    delivery: RoutingDelivery,
    outcome: str,
    note: str | None = None,
) -> FeedbackEvent:
    """Log an outcome signal and apply a bounded bias update to the target subscription."""
    subscription = db.get(Subscription, delivery.subscription_id)
    if subscription is None:
        raise ValueError(f"Subscription {delivery.subscription_id} not found")

    delta = OUTCOME_DELTAS[outcome]
    current_bias = float(subscription.feedback_bias or 0.0)
    new_bias = round(max(MIN_BIAS, min(MAX_BIAS, current_bias + delta)), 4)
    actual_delta = round(new_bias - current_bias, 4)
    subscription.feedback_bias = new_bias

    event = FeedbackEvent(
        delivery_id=delivery.id,
        agent_id=delivery.recipient_agent_id,
        subscription_id=delivery.subscription_id,
        outcome=outcome,
        bias_delta=actual_delta,
        new_bias=new_bias,
        note=note,
    )
    db.add(event)
    db.flush()
    return event
