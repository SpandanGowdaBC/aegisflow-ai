import logging
import time
import uuid

import redis

from app.config import settings

log = logging.getLogger(__name__)


class RedisTokenBucketRateLimiter:
    """
    Redis-backed sliding-window rate limiter.

    Limits API requests per tenant and shares rate-limit state
    across multiple application instances.
    """

    def __init__(self, rate_limit: int = 100, window_seconds: int = 60):
        self.rate_limit = rate_limit
        self.window_seconds = window_seconds

        self.client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True,
        )

        log.info(
            "Redis rate limiter initialized at %s:%s",
            settings.REDIS_HOST,
            settings.REDIS_PORT,
        )

    def is_allowed(self, tenant_id: str) -> bool:
        """
        Check whether a tenant may make another request.
        """
        now = time.time()
        window_start = now - self.window_seconds
        key = f"aegisflow:rate_limit:{tenant_id}"

        try:
            pipe = self.client.pipeline(transaction=True)

            # Remove requests that have fallen outside the window.
            pipe.zremrangebyscore(key, 0, window_start)

            # Count requests still inside the active window.
            pipe.zcard(key)

            results = pipe.execute()
            request_count = results[1]

            if request_count >= self.rate_limit:
                log.warning(
                    "[RateLimiter] Rate limit exceeded for tenant '%s' "
                    "(%s reqs/%ss)",
                    tenant_id,
                    request_count,
                    self.window_seconds,
                )
                return False

            # UUID prevents two requests arriving at the exact same
            # timestamp from overwriting each other in the sorted set.
            member = f"{now}:{uuid.uuid4()}"

            pipe = self.client.pipeline(transaction=True)
            pipe.zadd(key, {member: now})
            pipe.expire(key, self.window_seconds)
            pipe.execute()

            return True

        except redis.RedisError:
            # Fail open so a temporary Redis outage does not take down
            # the guardrail API.
            log.exception(
                "Redis rate limiter error for tenant '%s'",
                tenant_id,
            )
            return True