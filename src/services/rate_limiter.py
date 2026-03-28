import time
import logging
from src.config.settings import settings
from src.services.redis_client import RedisClient

logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self, redis_client: RedisClient):
        self.redis = redis_client
        self.capacity = settings.RATE_LIMIT_CAPACITY
        self.refill_rate = settings.RATE_LIMIT_REFILL_RATE

    def _get_key(self, client_ip: str) -> str:
        return f"rate_limit:{client_ip}"

    def is_allowed(self, client_ip: str) -> tuple[bool, int]:
        """
        Check if the request is allowed under the Token Bucket algorithm.
        Returns (allowed: bool, retry_after_seconds: int)
        """
        key = self._get_key(client_ip)
        now = time.time()

        def atomic_token_bucket(pipe):
            pipe.watch(key)
            data = self.redis.hgetall(key)

            tokens = float(data.get("tokens", self.capacity))
            last_refill = float(data.get("last_refill_time", now))

            # Refill tokens based on elapsed time
            elapsed = now - last_refill
            tokens = min(self.capacity, tokens + elapsed * self.refill_rate)

            pipe.multi()
            if tokens >= 1:
                pipe.hset(key, mapping={
                    "tokens": tokens - 1,
                    "last_refill_time": now
                })
                pipe.expire(key, int(self.capacity / self.refill_rate) + 10)
                return True
            else:
                pipe.hset(key, mapping={
                    "tokens": tokens,
                    "last_refill_time": now
                })
                pipe.expire(key, int(self.capacity / self.refill_rate) + 10)
                return False

        try:
            pipe = self.redis.client.pipeline()
            pipe.watch(key)
            data = self.redis.hgetall(key)

            tokens = float(data.get("tokens", self.capacity))
            last_refill = float(data.get("last_refill_time", now))

            elapsed = now - last_refill
            tokens = min(self.capacity, tokens + elapsed * self.refill_rate)

            pipe.multi()
            if tokens >= 1:
                pipe.hset(key, mapping={
                    "tokens": tokens - 1,
                    "last_refill_time": now
                })
                pipe.expire(key, int(self.capacity / self.refill_rate) + 10)
                pipe.execute()
                logger.info(f"Rate limit ALLOWED for {client_ip}, tokens remaining: {tokens - 1:.2f}")
                return True, 0
            else:
                pipe.hset(key, mapping={
                    "tokens": tokens,
                    "last_refill_time": now
                })
                pipe.expire(key, int(self.capacity / self.refill_rate) + 10)
                pipe.execute()
                retry_after = int((1 - tokens) / self.refill_rate) + 1
                logger.warning(f"Rate limit EXCEEDED for {client_ip}, retry after {retry_after}s")
                return False, retry_after
        except Exception as e:
            logger.error(f"Rate limiter error for {client_ip}: {e}")
            # Fail open: allow request if Redis fails
            return True, 0
