import uuid

from app.middleware.rate_limiter import RedisTokenBucketRateLimiter


def test_redis_rate_limiter_blocks_after_limit():
    rate_limiter = RedisTokenBucketRateLimiter(
        rate_limit=2,
        window_seconds=60,
    )

    # Unique tenant prevents previous test data from affecting this test.
    tenant_id = f"pytest-{uuid.uuid4()}"

    try:
        assert rate_limiter.is_allowed(tenant_id) is True
        assert rate_limiter.is_allowed(tenant_id) is True
        assert rate_limiter.is_allowed(tenant_id) is False

        key = f"aegisflow:rate_limit:{tenant_id}"

        # Prove the request state was actually persisted in Redis.
        assert rate_limiter.client.zcard(key) == 2

    finally:
        # Keep Redis clean after the integration test.
        rate_limiter.client.delete(
            f"aegisflow:rate_limit:{tenant_id}"
        )