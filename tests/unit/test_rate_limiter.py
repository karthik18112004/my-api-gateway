import pytest
from unittest.mock import MagicMock, patch
import time


def make_rate_limiter(tokens=100, last_refill=None):
    from src.services.rate_limiter import RateLimiter
    redis_mock = MagicMock()
    rl = RateLimiter(redis_mock)
    return rl, redis_mock


def test_rate_limiter_allows_when_tokens_available():
    from src.services.rate_limiter import RateLimiter
    redis_mock = MagicMock()
    redis_mock.hgetall.return_value = {"tokens": "50", "last_refill_time": str(time.time())}

    pipe_mock = MagicMock()
    pipe_mock.__enter__ = MagicMock(return_value=pipe_mock)
    pipe_mock.__exit__ = MagicMock(return_value=False)
    redis_mock.client.pipeline.return_value = pipe_mock

    rl = RateLimiter(redis_mock)
    allowed, retry_after = rl.is_allowed("127.0.0.1")

    assert allowed is True
    assert retry_after == 0


def test_rate_limiter_denies_when_no_tokens():
    from src.services.rate_limiter import RateLimiter
    redis_mock = MagicMock()
    now = time.time()
    redis_mock.hgetall.return_value = {"tokens": "0.0", "last_refill_time": str(now)}

    pipe_mock = MagicMock()
    redis_mock.client.pipeline.return_value = pipe_mock

    rl = RateLimiter(redis_mock)
    # Patch refill rate to 0 to prevent token refill
    rl.refill_rate = 0
    rl.capacity = 10

    allowed, retry_after = rl.is_allowed("127.0.0.1")

    assert allowed is False
    assert retry_after > 0


def test_rate_limiter_refills_tokens_over_time():
    from src.services.rate_limiter import RateLimiter
    redis_mock = MagicMock()
    past_time = time.time() - 5  # 5 seconds ago
    redis_mock.hgetall.return_value = {"tokens": "0.0", "last_refill_time": str(past_time)}

    pipe_mock = MagicMock()
    redis_mock.client.pipeline.return_value = pipe_mock

    rl = RateLimiter(redis_mock)
    rl.refill_rate = 10  # 10 tokens/sec => 50 tokens refilled in 5 seconds
    rl.capacity = 100

    allowed, retry_after = rl.is_allowed("127.0.0.1")
    assert allowed is True


def test_rate_limiter_fails_open_on_redis_error():
    from src.services.rate_limiter import RateLimiter
    redis_mock = MagicMock()
    redis_mock.hgetall.side_effect = Exception("Redis down")

    rl = RateLimiter(redis_mock)
    # Should fail open
    allowed, retry_after = rl.is_allowed("127.0.0.1")
    assert allowed is True
