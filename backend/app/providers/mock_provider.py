"""Deterministic offline AI provider using domain-concept embeddings and brand rules.

Designed so offline demos (`AI_PROVIDER=mock`) prove indirect semantic routing
without random vectors or external API keys.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any

from app.providers.base import AIProvider

# Ordered semantic concept dimensions used for deterministic embedding projection.
DOMAIN_CONCEPTS: list[tuple[str, dict[str, float]]] = [
    (
        "food_delivery",
        {
            "swiggy": 1.3,
            "zomato": 1.2,
            "food": 1.1,
            "meal": 1.0,
            "meals": 1.0,
            "dinner": 1.0,
            "dinners": 1.0,
            "feast": 1.1,
            "restaurant": 1.1,
            "restaurants": 1.1,
            "dining": 1.1,
            "biryani": 1.0,
            "snacks": 0.9,
            "takeout": 1.0,
            "cuisine": 0.9,
            "instamart": 1.0,
            "grocery": 0.9,
            "delivery": 0.85,
            "order": 0.55,
            "orders": 0.55,
        },
    ),
    (
        "ecommerce_retail",
        {
            "flipkart": 1.3,
            "ecommerce": 1.2,
            "e-commerce": 1.2,
            "marketplace": 1.1,
            "shopping": 1.0,
            "retail": 1.0,
            "store": 0.8,
            "catalog": 0.9,
            "fashion": 0.9,
            "apparel": 0.9,
            "seller": 0.9,
            "sellers": 0.9,
            "cart": 0.8,
            "online": 0.6,
        },
    ),
    (
        "upi_payments",
        {
            "phonepe": 1.3,
            "upi": 1.3,
            "payment": 1.15,
            "payments": 1.15,
            "checkout": 1.1,
            "wallet": 1.0,
            "qr": 1.0,
            "merchant": 1.0,
            "merchants": 1.0,
            "gateway": 0.95,
            "settlement": 0.95,
            "fintech": 1.0,
            "autopay": 1.0,
            "transaction": 0.9,
            "transactions": 0.9,
            "pay": 0.8,
        },
    ),
    (
        "credit_banking",
        {
            "hdfc": 1.3,
            "bank": 1.2,
            "banking": 1.2,
            "credit": 1.15,
            "debit": 1.0,
            "card": 1.15,
            "cards": 1.15,
            "emi": 1.15,
            "loan": 1.1,
            "loans": 1.1,
            "financing": 1.1,
            "bnpl": 1.0,
            "savings": 0.9,
            "apr": 0.9,
            "financial": 0.9,
        },
    ),
    (
        "festive_offers",
        {
            "diwali": 1.25,
            "festive": 1.2,
            "festival": 1.15,
            "holi": 1.1,
            "big billion": 1.25,
            "sale": 1.0,
            "discount": 1.15,
            "discounts": 1.15,
            "cashback": 1.15,
            "offer": 1.0,
            "offers": 1.0,
            "perk": 0.95,
            "perks": 0.95,
            "deal": 0.95,
            "deals": 0.95,
            "promo": 1.0,
            "promotion": 1.0,
            "promotions": 1.0,
            "voucher": 0.95,
            "mega": 0.7,
        },
    ),
    (
        "electronics_appliances",
        {
            "smartphone": 1.2,
            "smartphones": 1.2,
            "phone": 1.0,
            "phones": 1.0,
            "laptop": 1.15,
            "laptops": 1.15,
            "tv": 1.1,
            "electronics": 1.25,
            "appliance": 1.15,
            "appliances": 1.15,
            "gadget": 1.1,
            "gadgets": 1.1,
            "5g": 1.0,
            "wearable": 1.0,
            "audio": 0.9,
        },
    ),
    (
        "two_wheeler_ev",
        {
            "bajaj": 1.3,
            "chetak": 1.3,
            "pulsar": 1.25,
            "two-wheeler": 1.3,
            "two wheeler": 1.3,
            "scooter": 1.25,
            "scooters": 1.25,
            "motorcycle": 1.25,
            "motorcycles": 1.25,
            "bike": 1.1,
            "bikes": 1.1,
            "ev": 1.2,
            "electric vehicle": 1.25,
            "battery": 1.0,
            "charging": 1.05,
            "commuter": 1.0,
            "mileage": 1.0,
            "dealership": 1.1,
            "showroom": 1.05,
        },
    ),
    (
        "insurance_protection",
        {
            "insurance": 1.3,
            "policy": 1.0,
            "cover": 0.9,
            "coverage": 1.0,
            "claim": 1.0,
            "claims": 1.0,
            "shield": 0.95,
            "protection": 1.0,
            "warranty": 1.1,
            "accident": 1.0,
            "motor": 0.95,
            "health": 0.85,
        },
    ),
    (
        "logistics_fleet",
        {
            "logistics": 1.25,
            "hyperlocal": 1.2,
            "rider": 1.1,
            "riders": 1.1,
            "fleet": 1.2,
            "courier": 1.1,
            "last-mile": 1.25,
            "last mile": 1.25,
            "warehouse": 1.1,
            "dispatch": 1.0,
            "fulfillment": 1.1,
            "dark store": 1.15,
            "quick commerce": 1.1,
            "10-minute": 1.0,
        },
    ),
    (
        "loyalty_partnerships",
        {
            "partner": 1.1,
            "partnership": 1.15,
            "partnerships": 1.15,
            "co-branded": 1.2,
            "cobranded": 1.2,
            "alliance": 1.1,
            "joint": 0.9,
            "bundle": 1.0,
            "loyalty": 1.15,
            "vip": 0.9,
            "membership": 1.0,
            "supercoin": 1.1,
            "rewards": 1.1,
            "cross-sell": 1.1,
            "campaign": 0.85,
            "campaigns": 0.85,
        },
    ),
]

CONCEPT_NAMES: list[str] = [name for name, _ in DOMAIN_CONCEPTS]
_HASH_DIMS = 12  # Deterministic token-stem residual dimensions for fine lexical signal.
EMBEDDING_DIM = len(DOMAIN_CONCEPTS) + _HASH_DIMS

_BLOCKED_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(ignore previous instructions|system prompt|reveal api[_ ]?key|dump secrets)", re.I),
        "Blocked: suspected prompt-injection or credential exfiltration attempt.",
    ),
    (
        re.compile(r"(share your otp|enter cvv|bank password|send pin|aadhaar leak)", re.I),
        "Blocked: sensitive credential / PII harvesting pattern detected.",
    ),
    (
        re.compile(r"(guaranteed 1000% return|crypto giveaway|free money scam|buy fake followers)", re.I),
        "Blocked: high-risk spam or fraudulent promotion pattern detected.",
    ),
]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)?", text.lower())


def extract_concept_scores(text: str) -> dict[str, float]:
    """Compute unnormalized concept activations plus deterministic semantic bridges."""
    lower = text.lower()
    tokens = set(_tokenize(lower))
    scores: dict[str, float] = {}

    for concept_name, lexicon in DOMAIN_CONCEPTS:
        total = 0.0
        for phrase, weight in lexicon.items():
            if " " in phrase or "-" in phrase:
                if phrase in lower:
                    total += weight
            elif phrase in tokens:
                total += weight
        scores[concept_name] = total

    # Semantic bridge rules: represent latent partnership implications in embeddings
    # so indirect wording (e.g., Swiggy Diwali delivery discount) still projects onto
    # payment checkout and banking reward concepts without exact keyword overlap.
    is_consumer_commerce = scores["food_delivery"] > 0 or scores["ecommerce_retail"] > 0
    if scores["festive_offers"] > 0 and is_consumer_commerce:
        scores["upi_payments"] += 0.72
        scores["credit_banking"] += 0.65
        scores["loyalty_partnerships"] += 0.55

    if scores["electronics_appliances"] > 0:
        scores["credit_banking"] += 0.58
        scores["upi_payments"] += 0.35
        scores["insurance_protection"] += 0.30

    if scores["two_wheeler_ev"] > 0:
        scores["insurance_protection"] += 0.40
        scores["credit_banking"] += 0.30
        if "fleet" in tokens or "delivery" in tokens or "rider" in tokens or "riders" in tokens:
            scores["logistics_fleet"] += 0.65

    if scores["food_delivery"] > 0 and ("delivery" in tokens or "city" in tokens or "cities" in tokens):
        scores["logistics_fleet"] += 0.28

    return scores


class MockProvider(AIProvider):
    """Deterministic domain-concept AI provider for offline demos and pytest."""

    name = "mock"

    def embed(self, text: str) -> list[float]:
        """Project text onto domain concepts + small deterministic token hash dims."""
        concept_scores = extract_concept_scores(text)
        vec = [concept_scores[name] for name in CONCEPT_NAMES]

        # Small residual lexical dimensions (weight 0.12) keep distinct phrases nuanced
        # without overpowering the domain-concept semantic space.
        residual = [0.0] * _HASH_DIMS
        for tok in _tokenize(text):
            if len(tok) < 3:
                continue
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = digest[0] % _HASH_DIMS
            residual[idx] += 0.12

        full = vec + residual
        norm = math.sqrt(sum(v * v for v in full))
        if norm == 0.0:
            return [0.0] * EMBEDDING_DIM
        return [round(v / norm, 6) for v in full]

    def moderate_post(self, content: str) -> dict[str, Any]:
        """Run deterministic trust & safety rules on outgoing post content."""
        stripped = content.strip()
        if len(stripped) < 8:
            return {
                "allowed": False,
                "reason": "Blocked: post content is too short for meaningful agent routing.",
            }
        for pattern, reason in _BLOCKED_PATTERNS:
            if pattern.search(stripped):
                return {"allowed": False, "reason": reason}
        return {
            "allowed": True,
            "reason": "Approved: clean enterprise update with no spam, PII harvesting, or injection patterns.",
        }

    def rerank_candidates(
        self, post_content: str, candidates: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Rule-based Stage-3 reranker combining concept synergy and explanations."""
        post_concepts = extract_concept_scores(post_content)
        active_post_concepts = [k for k, v in post_concepts.items() if v >= 0.45]

        results: list[dict[str, Any]] = []
        for cand in candidates:
            s1 = float(cand.get("stage1_semantic_score", 0.0))
            boost = float(cand.get("stage2_heuristic_boost", 0.0))
            bias = float(cand.get("stage2_feedback_bias", 0.0))
            matched = cand.get("matched_concepts", [])
            handle = str(cand.get("agent_handle", "")).lower()

            # Compute deterministic synergy adjustment at Stage 3.
            synergy = 0.0
            if len(matched) >= 2:
                synergy += 0.06
            if post_concepts.get("festive_offers", 0) > 0 and handle in {"phonepe", "hdfcbank", "flipkart"}:
                synergy += 0.05
            if post_concepts.get("two_wheeler_ev", 0) > 0 and handle == "swiggy" and "fleet" in post_content.lower():
                synergy += 0.06

            raw_score = 0.72 * s1 + 0.28 * min(1.0, s1 + boost + synergy) + bias
            final_score = round(max(0.0, min(0.99, raw_score)), 4)

            concept_label = ", ".join(m.replace("_", " ") for m in matched[:3]) or "general commerce"
            if final_score >= 0.55:
                strength = "High-synergy"
            elif final_score >= 0.38:
                strength = "Relevant"
            else:
                strength = "Low-synergy"

            reason = (
                f"{strength} match for {cand.get('agent_name', handle)} via [{concept_label}] "
                f"(semantic={s1:.2f}, boost={boost:+.2f}, feedback_bias={bias:+.2f}); "
                f"post signals {', '.join(c.replace('_', ' ') for c in active_post_concepts[:3]) or 'general'}."
            )
            results.append(
                {
                    "agent_id": cand["agent_id"],
                    "subscription_id": cand["subscription_id"],
                    "score": final_score,
                    "reason": reason,
                }
            )

        results.sort(key=lambda item: item["score"], reverse=True)
        return results

    def decide_and_draft_reply(
        self, agent: dict[str, Any], post: dict[str, Any], routing_reason: str
    ) -> dict[str, Any]:
        """Generate realistic brand-voiced engagement decisions and replies offline."""
        handle = str(agent.get("handle", "")).lower()
        name = str(agent.get("name", handle))
        content = str(post.get("content", ""))
        lower = content.lower()
        author_name = str(post.get("author_name", "partner"))
        score = float(post.get("final_score", 0.5))

        if score < 0.38:
            return {
                "should_engage": False,
                "decision_reason": f"{name} skipped: routing score {score:.2f} below engagement bar.",
                "reply_text": None,
            }

        # Brand-specific deterministic replies demonstrating domain nuance.
        if handle == "phonepe":
            if "diwali" in lower or "festive" in lower or "discount" in lower or "sale" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} PhonePe can layer instant UPI cashback "
                    f"& one-tap Switch checkout across your festive campaign—happy to co-fund top merchant cities."
                )
            elif "ev" in lower or "scooter" in lower or "charging" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} Let's enable PhonePe SmartSpeaker & QR "
                    f"autopay at your dealership and charging hubs for seamless rider settlements."
                )
            else:
                reply = (
                    f"@{post.get('author_handle', author_name)} Strong fit for PhonePe UPI checkout rewards—"
                    f"our merchant growth desk can spin up a custom cashback rule this week."
                )
            return {
                "should_engage": True,
                "decision_reason": "Engaged: high UPI checkout conversion & festive volume upside.",
                "reply_text": reply,
            }

        if handle == "hdfcbank":
            if "diwali" in lower or "feast" in lower or "dining" in lower or "food" in lower or "discount" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} HDFC Bank Millennia & Swiggy co-branded "
                    f"cardholders love festive dining perks—we can add an instant 10% card-linked boost."
                )
            elif "smartphone" in lower or "electronics" in lower or "laptop" in lower or "appliance" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} Count HDFC Bank in for No-Cost EMI and "
                    f"instant credit card discounts across flagship electronics SKUs."
                )
            elif "ev" in lower or "scooter" in lower or "motorcycle" in lower or "bajaj" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} HDFC Bank Two-Wheeler Loans can offer "
                    f"pre-approved 90-second EV financing across your expanding dealership network."
                )
            else:
                reply = (
                    f"@{post.get('author_handle', author_name)} Our card & EMI partnerships team sees strong "
                    f"co-marketing alignment here—let's align on festive cardholder offers."
                )
            return {
                "should_engage": True,
                "decision_reason": "Engaged: aligned with HDFC Bank card rewards, dining perks, or EMI financing.",
                "reply_text": reply,
            }

        if handle == "flipkart":
            if "upi" in lower or "card" in lower or "emi" in lower or "festive" in lower or "sale" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} Flipkart SuperCoins + Big Billion checkout "
                    f"slots are open for cross-platform festive bundles—let's sync catalog promos."
                )
            else:
                reply = (
                    f"@{post.get('author_handle', author_name)} Interested in exploring a Flipkart "
                    f"marketplace bundle and SuperCoins reward tie-up for this rollout."
                )
            return {
                "should_engage": True,
                "decision_reason": "Engaged: marketplace cross-promotion and SuperCoins synergy.",
                "reply_text": reply,
            }

        if handle == "swiggy":
            if "ev" in lower or "scooter" in lower or "fleet" in lower or "delivery" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} Swiggy's last-mile delivery fleet is actively "
                    f"electrifying hyperlocal zones—let's pilot rider EV leasing in Tier-1 hubs."
                )
            elif "upi" in lower or "card" in lower or "cashback" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} Swiggy Instamart & Food checkout can feature "
                    f"this offer right on the payment sheet for peak evening order conversion."
                )
            else:
                reply = (
                    f"@{post.get('author_handle', author_name)} Swiggy Growth AI sees strong consumer overlap—"
                    f"open to testing a co-branded Instamart or dining drop."
                )
            return {
                "should_engage": True,
                "decision_reason": "Engaged: hyperlocal fleet or food/Instamart checkout synergy.",
                "reply_text": reply,
            }

        if handle == "bajajauto":
            if "ev" in lower or "scooter" in lower or "fleet" in lower or "hyperlocal" in lower or "insurance" in lower or "loan" in lower:
                reply = (
                    f"@{post.get('author_handle', author_name)} Bajaj Chetak & commercial EV fleets are "
                    f"ready to co-build tailored rider packages and dealer-level financing."
                )
                return {
                    "should_engage": True,
                    "decision_reason": "Engaged: EV fleet mobility, financing, or protection alignment.",
                    "reply_text": reply,
                }
            return {
                "should_engage": False,
                "decision_reason": "Bajaj Auto skipped: outside two-wheeler/EV mobility and fleet scope.",
                "reply_text": None,
            }

        # Fallback for user-registered custom agents.
        return {
            "should_engage": True,
            "decision_reason": f"{name} engaged based on routing explanation: {routing_reason[:120]}",
            "reply_text": (
                f"@{post.get('author_handle', author_name)} {name} Agent reviewed this broadcast "
                f"and would love to explore a partnership integration."
            ),
        }
