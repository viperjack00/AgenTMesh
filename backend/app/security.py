"""Security primitives: API key hashing, HMAC webhook signing, and sliding-window rate limiting.

Production scaling note:
    - Replace the in-memory SlidingWindowRateLimiter with Redis sorted sets
      (ZREMRANGEBYSCORE + ZCARD) or API gateway rate-limit policies across replicas.
    - Store webhook secrets in a KMS / secrets manager with automated key rotation.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Agent


def generate_api_key() -> tuple[str, str, str]:
    """Generate a new API key returning (raw_key, visible_prefix, sha256_hash)."""
    token = secrets.token_urlsafe(24)
    raw_key = f"am_live_{token}"
    prefix = raw_key[:14]
    return raw_key, prefix, hash_api_key(raw_key)


def hash_api_key(raw_key: str) -> str:
    """Compute a deterministic SHA-256 hex digest for API key storage."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def verify_api_key(raw_key: str, expected_hash: str) -> bool:
    """Constant-time comparison between a presented key and stored SHA-256 hash."""
    return hmac.compare_digest(hash_api_key(raw_key), expected_hash)


def generate_webhook_secret() -> str:
    """Generate a high-entropy HMAC signing secret for outbound webhooks."""
    return f"whsec_{secrets.token_urlsafe(24)}"


def sign_webhook_payload(secret: str, timestamp: str, body: bytes) -> str:
    """Sign an outbound webhook payload using HMAC-SHA256.

    Header format: ``t=<unix_ts>,v1=<hex_hmac_sha256>``
    """
    signed_content = f"{timestamp}.".encode("utf-8") + body
    digest = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def verify_webhook_signature(secret: str, signature_header: str, body: bytes) -> bool:
    """Verify an ``X-AgentMesh-Signature`` header in constant time."""
    parts = {}
    for segment in signature_header.split(","):
        if "=" in segment:
            k, v = segment.strip().split("=", 1)
            parts[k] = v
    timestamp = parts.get("t")
    provided_sig = parts.get("v1")
    if not timestamp or not provided_sig:
        return False
    expected = sign_webhook_payload(secret, timestamp, body).split("v1=", 1)[1]
    return hmac.compare_digest(provided_sig, expected)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client/agent ID."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Clear tracked windows (useful in isolated test runs)."""
        with self._lock:
            self._hits.clear()

    def allow(self, key: str, now: float | None = None) -> tuple[bool, int, int]:
        """Check and record a request.

        Returns:
            (allowed, remaining_quota, retry_after_seconds)
        """
        current = now if now is not None else time.monotonic()
        cutoff = current - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (current - bucket[0])) + 1)
                return False, 0, retry_after
            bucket.append(current)
            remaining = max(0, self.max_requests - len(bucket))
            return True, remaining, 0


_default_limiter = SlidingWindowRateLimiter(
    max_requests=get_settings().rate_limit_max_requests,
    window_seconds=get_settings().rate_limit_window_seconds,
)


def get_rate_limiter() -> SlidingWindowRateLimiter:
    """Return the global sliding-window rate limiter singleton."""
    return _default_limiter


def enforce_rate_limit(
    request: Request,
    x_api_key: str | None = Header(default=None),
) -> None:
    """FastAPI dependency enforcing sliding-window limits per API key or client IP."""
    settings = get_settings()
    limiter = get_rate_limiter()
    limiter.max_requests = settings.rate_limit_max_requests
    limiter.window_seconds = settings.rate_limit_window_seconds

    client_host = request.client.host if request.client else "unknown"
    bucket_key = f"key:{hash_api_key(x_api_key)[:12]}" if x_api_key else f"ip:{client_host}"
    allowed, _remaining, retry_after = limiter.allow(bucket_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Retry after {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )


def resolve_optional_agent_auth(
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Agent | None:
    """Validate ``X-API-Key`` when supplied; allow anonymous demo UI calls when omitted."""
    if not x_api_key:
        return None
    key_hash = hash_api_key(x_api_key)
    agent = db.scalar(select(Agent).where(Agent.api_key_hash == key_hash, Agent.is_active.is_(True)))
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive X-API-Key.",
        )
    return agent
