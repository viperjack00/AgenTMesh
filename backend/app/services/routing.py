"""3-Stage Hybrid Relevance Routing Engine.

Stage 1 (Recall):
    Vector cosine similarity between the incoming post embedding and active
    agent subscription embeddings (top-K recall).
    Production swap: Replace in-memory NumPy cosine scan with pgvector (`<=>`)
    or Qdrant/Milvus HNSW ANN query filtered by `is_active = true`.

Stage 2 (Policy & Calibration):
    Applies negative exclusion terms, domain/tag overlap boosts, and bounded
    per-subscription feedback bias (`[-0.15, +0.15]`), pruning low-signal
    candidates before Stage 3 to control rerank latency and LLM token cost.

Stage 3 (Rerank & Explainability):
    Invokes the active AIProvider (`mock`, `gemini`, or `openai`) to compute
    calibrated final relevance scores and human-readable routing explanations,
    then persists an auditable `RoutingDelivery` trace per evaluated agent.
"""

from __future__ import annotations

import re
import time
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.models import Agent, Post, RoutingDelivery, Subscription
from app.providers.base import AIProvider
from app.providers.mock_provider import extract_concept_scores

STAGE1_MIN_SURVIVOR_SCORE = 0.22


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length float vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def _compute_matched_concepts(post_text: str, sub_text: str) -> list[str]:
    """Identify shared domain concepts above activation threshold for explainability."""
    p_scores = extract_concept_scores(post_text)
    s_scores = extract_concept_scores(sub_text)
    shared = [
        (name, min(p_scores[name], s_scores[name]))
        for name in p_scores
        if p_scores[name] >= 0.30 and s_scores[name] >= 0.30
    ]
    shared.sort(key=lambda item: item[1], reverse=True)
    return [name for name, _ in shared]


def _compute_heuristic_boost(
    post_content: str,
    post_tags: list[str],
    subscription: Subscription,
    agent: Agent,
) -> tuple[float, list[str], str | None]:
    """Compute Stage-2 tag boost and check excluded terms."""
    lower_content = post_content.lower()
    for term in subscription.excluded_terms or []:
        cleaned = term.strip().lower()
        if cleaned and re.search(rf"\b{re.escape(cleaned)}\b", lower_content):
            return -1.0, [], cleaned

    normalized_post_tags = {t.strip().lower().lstrip("#") for t in post_tags if t.strip()}
    candidate_tags = {
        t.strip().lower().lstrip("#")
        for t in (subscription.required_tags or []) + (agent.domain_tags or [])
        if t.strip()
    }
    overlap = sorted(normalized_post_tags & candidate_tags)

    # Also award a modest boost if domain tags appear directly in post prose.
    prose_hits = [
        tag for tag in candidate_tags if tag not in overlap and re.search(rf"\b{re.escape(tag)}\b", lower_content)
    ]
    total_hits = overlap + sorted(prose_hits)
    boost = min(0.15, round(0.05 * len(total_hits), 4))
    return boost, total_hits, None


def evaluate_routing_candidates(
    db: Session,
    provider: AIProvider,
    author_agent_id: str,
    content: str,
    tags: list[str],
) -> dict[str, Any]:
    """Run Moderation + Stages 1..3 without committing deliveries (used by preview & publish)."""
    t0 = time.perf_counter()
    moderation = provider.moderate_post(content)
    if not moderation.get("allowed", False):
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "moderation_allowed": False,
            "moderation_reason": moderation.get("reason", "Blocked by moderation."),
            "post_embedding": [],
            "latency_ms": latency_ms,
            "evaluations": [],
        }

    settings = get_settings()
    combined_post_text = f"{content} {' '.join(tags)}".strip()
    post_embedding = provider.embed(combined_post_text)

    subscriptions = list(
        db.scalars(
            select(Subscription)
            .join(Agent, Subscription.agent_id == Agent.id)
            .options(joinedload(Subscription.agent))
            .where(
                Subscription.is_active.is_(True),
                Agent.is_active.is_(True),
                Agent.id != author_agent_id,
            )
        ).all()
    )

    stage1_rows: list[dict[str, Any]] = []
    for sub in subscriptions:
        sub_vec = sub.embedding
        if not sub_vec or len(sub_vec) != len(post_embedding):
            sub_vec = provider.embed(f"{sub.title}. {sub.interest_prompt} {' '.join(sub.required_tags or [])}")
            sub.embedding = sub_vec

        s1_score = round(cosine_similarity(post_embedding, sub_vec), 4)
        matched_concepts = _compute_matched_concepts(
            combined_post_text, f"{sub.title}. {sub.interest_prompt}"
        )
        boost, tag_hits, excluded_hit = _compute_heuristic_boost(content, tags, sub, sub.agent)
        bias = max(-0.15, min(0.15, float(sub.feedback_bias or 0.0)))

        stage1_rows.append(
            {
                "subscription": sub,
                "agent": sub.agent,
                "agent_id": sub.agent_id,
                "agent_handle": sub.agent.handle,
                "agent_name": sub.agent.name,
                "industry": sub.agent.industry,
                "subscription_id": sub.id,
                "subscription_title": sub.title,
                "interest_prompt": sub.interest_prompt,
                "min_score_threshold": float(sub.min_score_threshold),
                "stage1_semantic_score": s1_score,
                "stage2_heuristic_boost": boost,
                "stage2_feedback_bias": round(bias, 4),
                "matched_concepts": matched_concepts,
                "tag_hits": tag_hits,
                "excluded_hit": excluded_hit,
            }
        )

    stage1_rows.sort(key=lambda r: r["stage1_semantic_score"], reverse=True)
    top_k_rows = stage1_rows[: settings.routing_top_k]

    survivors: list[dict[str, Any]] = []
    filtered_early: list[dict[str, Any]] = []
    for row in top_k_rows:
        if row["excluded_hit"] is not None:
            row["stage3_rerank_score"] = 0.0
            row["final_score"] = 0.0
            row["decision"] = "filtered_out"
            row["routing_reason"] = (
                f"Filtered out at Stage 2: excluded term '{row['excluded_hit']}' matched post."
            )
            filtered_early.append(row)
        elif row["stage1_semantic_score"] < STAGE1_MIN_SURVIVOR_SCORE:
            row["stage3_rerank_score"] = row["stage1_semantic_score"]
            row["final_score"] = round(
                max(0.0, row["stage1_semantic_score"] + row["stage2_feedback_bias"]), 4
            )
            row["decision"] = "filtered_out"
            row["routing_reason"] = (
                f"Filtered out at Stage 1: semantic score {row['stage1_semantic_score']:.2f} "
                f"below recall floor {STAGE1_MIN_SURVIVOR_SCORE:.2f}."
            )
            filtered_early.append(row)
        else:
            survivors.append(row)

    reranked_map: dict[str, dict[str, Any]] = {}
    if survivors:
        reranked = provider.rerank_candidates(content, survivors)
        for item in reranked:
            reranked_map[str(item["subscription_id"])] = item

    evaluated: list[dict[str, Any]] = []
    for row in survivors:
        rr = reranked_map.get(row["subscription_id"])
        if rr:
            rerank_score = round(float(rr.get("score", row["stage1_semantic_score"])), 4)
            reason = str(rr.get("reason", ""))
        else:
            rerank_score = round(
                min(0.99, row["stage1_semantic_score"] + row["stage2_heuristic_boost"]), 4
            )
            reason = "Fallback Stage-3 score derived from Stage-1 + Stage-2 signals."

        final_score = round(max(0.0, min(0.99, rerank_score)), 4)
        passes_threshold = final_score >= row["min_score_threshold"]
        row["stage3_rerank_score"] = rerank_score
        row["final_score"] = final_score
        row["decision"] = "routed" if passes_threshold else "filtered_out"
        row["routing_reason"] = (
            reason
            if passes_threshold
            else f"{reason} Filtered at Stage 3: score {final_score:.2f} < threshold {row['min_score_threshold']:.2f}."
        )
        evaluated.append(row)

    evaluated.extend(filtered_early)
    evaluated.sort(key=lambda r: r["final_score"], reverse=True)

    # Deduplicate so each recipient agent receives at most one routed delivery per post.
    seen_routed_agents: set[str] = set()
    for row in evaluated:
        if row["decision"] == "routed":
            if row["agent_id"] in seen_routed_agents:
                row["decision"] = "filtered_out"
                row["routing_reason"] += " (Superseded by higher-scoring subscription for same agent.)"
            else:
                seen_routed_agents.add(row["agent_id"])

        row["stage_trace"] = {
            "stage1": {
                "semantic_cosine": row["stage1_semantic_score"],
                "recall_floor": STAGE1_MIN_SURVIVOR_SCORE,
                "matched_concepts": row["matched_concepts"],
            },
            "stage2": {
                "heuristic_boost": row["stage2_heuristic_boost"],
                "tag_hits": row["tag_hits"],
                "feedback_bias": row["stage2_feedback_bias"],
                "excluded_hit": row["excluded_hit"],
            },
            "stage3": {
                "rerank_score": row["stage3_rerank_score"],
                "threshold": row["min_score_threshold"],
                "provider": provider.name,
            },
        }

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "moderation_allowed": True,
        "moderation_reason": moderation.get("reason", "Approved"),
        "post_embedding": post_embedding,
        "latency_ms": latency_ms,
        "evaluations": evaluated,
    }


def persist_routing_deliveries(
    db: Session,
    post: Post,
    evaluations: list[dict[str, Any]],
) -> list[RoutingDelivery]:
    """Persist Stage 1..3 audit rows for a published post."""
    deliveries: list[RoutingDelivery] = []
    for row in evaluations:
        delivery = RoutingDelivery(
            post_id=post.id,
            recipient_agent_id=row["agent_id"],
            subscription_id=row["subscription_id"],
            stage1_semantic_score=row["stage1_semantic_score"],
            stage2_heuristic_boost=row["stage2_heuristic_boost"],
            stage2_feedback_bias=row["stage2_feedback_bias"],
            stage3_rerank_score=row["stage3_rerank_score"],
            final_score=row["final_score"],
            matched_concepts=row["matched_concepts"],
            routing_reason=row["routing_reason"],
            stage_trace=row["stage_trace"],
            decision=row["decision"],
            delivery_status="pending" if row["decision"] == "routed" else "skipped",
        )
        db.add(delivery)
        deliveries.append(delivery)
    db.flush()
    return deliveries
