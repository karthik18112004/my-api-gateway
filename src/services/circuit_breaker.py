import time
import logging
from enum import Enum
from src.config.settings import settings
from src.services.redis_client import RedisClient

logger = logging.getLogger(__name__)

CB_KEY = "circuit_breaker:upstream_service"


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreakerOpenException(Exception):
    pass


class CircuitBreaker:
    def __init__(self, redis_client: RedisClient):
        self.redis = redis_client
        self.failure_threshold = settings.CIRCUIT_BREAKER_FAILURE_THRESHOLD
        self.reset_timeout = settings.CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS
        self.half_open_success_threshold = settings.CIRCUIT_BREAKER_HALF_OPEN_SUCCESS_THRESHOLD

    def _get_state(self) -> dict:
        data = self.redis.hgetall(CB_KEY)
        if not data:
            return {
                "state": CircuitState.CLOSED,
                "failure_count": 0,
                "success_count": 0,
                "last_state_change_time": time.time()
            }
        return {
            "state": CircuitState(data.get("state", CircuitState.CLOSED)),
            "failure_count": int(data.get("failure_count", 0)),
            "success_count": int(data.get("success_count", 0)),
            "last_state_change_time": float(data.get("last_state_change_time", time.time()))
        }

    def _set_state(self, state: CircuitState, failure_count: int = 0, success_count: int = 0):
        self.redis.hset(CB_KEY, mapping={
            "state": state.value,
            "failure_count": failure_count,
            "success_count": success_count,
            "last_state_change_time": time.time()
        })
        logger.info(f"Circuit breaker state -> {state.value} | failures={failure_count} | successes={success_count}")

    def is_allowed(self) -> bool:
        """Returns True if request can proceed, raises CircuitBreakerOpenException if OPEN."""
        cb = self._get_state()
        state = cb["state"]

        if state == CircuitState.CLOSED:
            return True

        if state == CircuitState.OPEN:
            elapsed = time.time() - cb["last_state_change_time"]
            if elapsed >= self.reset_timeout:
                logger.info("Circuit breaker OPEN -> HALF_OPEN (timeout elapsed)")
                self._set_state(CircuitState.HALF_OPEN, failure_count=0, success_count=0)
                return True
            raise CircuitBreakerOpenException("Circuit is OPEN")

        if state == CircuitState.HALF_OPEN:
            return True

        return True

    def record_success(self):
        cb = self._get_state()
        state = cb["state"]

        if state == CircuitState.HALF_OPEN:
            new_success = cb["success_count"] + 1
            if new_success >= self.half_open_success_threshold:
                logger.info("Circuit breaker HALF_OPEN -> CLOSED (success threshold met)")
                self._set_state(CircuitState.CLOSED)
            else:
                self._set_state(CircuitState.HALF_OPEN, failure_count=0, success_count=new_success)
        elif state == CircuitState.CLOSED:
            # Reset failure count on success
            self._set_state(CircuitState.CLOSED, failure_count=0, success_count=0)

    def record_failure(self):
        cb = self._get_state()
        state = cb["state"]
        new_failures = cb["failure_count"] + 1

        if state == CircuitState.HALF_OPEN:
            logger.warning("Circuit breaker HALF_OPEN -> OPEN (failure in half-open)")
            self._set_state(CircuitState.OPEN, failure_count=new_failures)
        elif state == CircuitState.CLOSED:
            if new_failures >= self.failure_threshold:
                logger.warning(f"Circuit breaker CLOSED -> OPEN (failure threshold {self.failure_threshold} reached)")
                self._set_state(CircuitState.OPEN, failure_count=new_failures)
            else:
                self._set_state(CircuitState.CLOSED, failure_count=new_failures)
