import hashlib
from dataclasses import dataclass

from django.core.cache import cache


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    retry_after: int


def check_rate_limit(
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int,
) -> RateLimitResult:
    """Fixed-window Valkey-backed rate limiter hashing identifiers to avoid storing raw IPs."""
    digest = hashlib.sha256(f"{scope}:{identifier}".encode()).hexdigest()[:32]
    key = f"rl:{scope}:{digest}"

    if cache.add(key, 1, timeout=window_seconds):
        return RateLimitResult(allowed=True, remaining=max(0, limit - 1), retry_after=0)

    try:
        current = int(cache.incr(key))
    except ValueError:
        cache.set(key, 1, timeout=window_seconds)
        current = 1

    if current > limit:
        return RateLimitResult(allowed=False, remaining=0, retry_after=window_seconds)

    return RateLimitResult(allowed=True, remaining=max(0, limit - current), retry_after=0)
