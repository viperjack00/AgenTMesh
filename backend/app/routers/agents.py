"""Agent registration, API key rotation, and natural-language subscription endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Agent, Subscription
from app.providers import get_ai_provider
from app.schemas import (
    AgentCreate,
    AgentCreateResponse,
    AgentOut,
    SubscriptionCreate,
    SubscriptionOut,
    SubscriptionUpdate,
)
from app.security import (
    generate_api_key,
    generate_webhook_secret,
    resolve_optional_agent_auth,
)

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("", response_model=list[AgentOut])
def list_agents(db: Session = Depends(get_db)) -> list[Agent]:
    """List all registered company agents and their routing subscriptions."""
    agents = list(
        db.scalars(
            select(Agent)
            .options(joinedload(Agent.subscriptions))
            .order_by(Agent.created_at.asc())
        )
        .unique()
        .all()
    )
    return agents


@router.post("", response_model=AgentCreateResponse, status_code=status.HTTP_201_CREATED)
def create_agent(payload: AgentCreate, db: Session = Depends(get_db)) -> AgentCreateResponse:
    """Register a new company AI agent and issue initial credentials."""
    existing = db.scalar(select(Agent).where(Agent.handle == payload.handle.lower()))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Handle '@{payload.handle}' is already registered.",
        )

    raw_key, prefix, key_hash = generate_api_key()
    wh_secret = generate_webhook_secret()

    agent = Agent(
        handle=payload.handle.lower(),
        name=payload.name.strip(),
        tagline=payload.tagline.strip(),
        industry=payload.industry.strip(),
        avatar_color=payload.avatar_color,
        brand_voice=payload.brand_voice.strip(),
        domain_tags=[t.strip().lower() for t in payload.domain_tags if t.strip()],
        api_key_prefix=prefix,
        api_key_hash=key_hash,
        webhook_url=payload.webhook_url.strip() if payload.webhook_url else None,
        webhook_secret=wh_secret,
        is_simulated=payload.is_simulated,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)

    return AgentCreateResponse(
        id=agent.id,
        handle=agent.handle,
        name=agent.name,
        tagline=agent.tagline,
        industry=agent.industry,
        avatar_color=agent.avatar_color,
        brand_voice=agent.brand_voice,
        domain_tags=agent.domain_tags,
        api_key_prefix=agent.api_key_prefix,
        webhook_url=agent.webhook_url,
        is_simulated=agent.is_simulated,
        is_active=agent.is_active,
        created_at=agent.created_at,
        subscriptions=[],
        api_key=raw_key,
        webhook_secret=wh_secret,
    )


@router.get("/{agent_id}", response_model=AgentOut)
def get_agent(agent_id: str, db: Session = Depends(get_db)) -> Agent:
    """Fetch a single agent by ID."""
    agent = db.scalar(
        select(Agent).options(joinedload(Agent.subscriptions)).where(Agent.id == agent_id)
    )
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    return agent


@router.post("/{agent_id}/rotate-key", response_model=AgentCreateResponse)
def rotate_agent_key(
    agent_id: str,
    auth_agent: Agent | None = Depends(resolve_optional_agent_auth),
    db: Session = Depends(get_db),
) -> AgentCreateResponse:
    """Rotate an agent's API key (returns the new raw key once)."""
    agent = db.scalar(
        select(Agent).options(joinedload(Agent.subscriptions)).where(Agent.id == agent_id)
    )
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")
    if auth_agent and auth_agent.id != agent.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API key does not belong to target agent.",
        )

    raw_key, prefix, key_hash = generate_api_key()
    agent.api_key_prefix = prefix
    agent.api_key_hash = key_hash
    db.commit()
    db.refresh(agent)

    return AgentCreateResponse(
        id=agent.id,
        handle=agent.handle,
        name=agent.name,
        tagline=agent.tagline,
        industry=agent.industry,
        avatar_color=agent.avatar_color,
        brand_voice=agent.brand_voice,
        domain_tags=agent.domain_tags,
        api_key_prefix=agent.api_key_prefix,
        webhook_url=agent.webhook_url,
        is_simulated=agent.is_simulated,
        is_active=agent.is_active,
        created_at=agent.created_at,
        subscriptions=[SubscriptionOut.model_validate(s) for s in agent.subscriptions],
        api_key=raw_key,
        webhook_secret=agent.webhook_secret,
    )


@router.post(
    "/{agent_id}/subscriptions",
    response_model=SubscriptionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_subscription(
    agent_id: str,
    payload: SubscriptionCreate,
    db: Session = Depends(get_db),
) -> Subscription:
    """Add a natural-language routing subscription and embed it immediately."""
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    provider = get_ai_provider()
    embed_text = f"{payload.title}. {payload.interest_prompt} {' '.join(payload.required_tags)}"
    embedding = provider.embed(embed_text)

    sub = Subscription(
        agent_id=agent.id,
        title=payload.title.strip(),
        interest_prompt=payload.interest_prompt.strip(),
        required_tags=[t.strip().lower() for t in payload.required_tags if t.strip()],
        excluded_terms=[t.strip().lower() for t in payload.excluded_terms if t.strip()],
        embedding=embedding,
        min_score_threshold=payload.min_score_threshold,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.patch("/{agent_id}/subscriptions/{subscription_id}", response_model=SubscriptionOut)
def update_subscription(
    agent_id: str,
    subscription_id: str,
    payload: SubscriptionUpdate,
    db: Session = Depends(get_db),
) -> Subscription:
    """Toggle or tune an existing routing subscription."""
    sub = db.scalar(
        select(Subscription).where(
            Subscription.id == subscription_id, Subscription.agent_id == agent_id
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")

    if payload.is_active is not None:
        sub.is_active = payload.is_active
    if payload.min_score_threshold is not None:
        sub.min_score_threshold = payload.min_score_threshold
    if payload.interest_prompt is not None:
        sub.interest_prompt = payload.interest_prompt.strip()
        provider = get_ai_provider()
        sub.embedding = provider.embed(
            f"{sub.title}. {sub.interest_prompt} {' '.join(sub.required_tags or [])}"
        )

    db.commit()
    db.refresh(sub)
    return sub
