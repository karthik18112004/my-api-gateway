import pytest
import time
from unittest.mock import MagicMock
from src.services.circuit_breaker import CircuitBreaker, CircuitBreakerOpenException, CircuitState


def make_cb(state=CircuitState.CLOSED, failure_count=0, success_count=0, last_change=None):
    redis_mock = MagicMock()
    last_change = last_change or time.time()
    redis_mock.hgetall.return_value = {
        "state": state.value,
        "failure_count": str(failure_count),
        "success_count": str(success_count),
        "last_state_change_time": str(last_change)
    }
    cb = CircuitBreaker(redis_mock)
    cb.failure_threshold = 3
    cb.reset_timeout = 30
    cb.half_open_success_threshold = 2
    return cb, redis_mock


def test_closed_state_allows_request():
    cb, _ = make_cb(CircuitState.CLOSED)
    assert cb.is_allowed() is True


def test_open_state_raises_exception():
    cb, _ = make_cb(CircuitState.OPEN, last_change=time.time())
    with pytest.raises(CircuitBreakerOpenException):
        cb.is_allowed()


def test_open_transitions_to_half_open_after_timeout():
    cb, redis_mock = make_cb(CircuitState.OPEN, last_change=time.time() - 60)
    result = cb.is_allowed()
    assert result is True
    redis_mock.hset.assert_called()


def test_half_open_allows_request():
    cb, _ = make_cb(CircuitState.HALF_OPEN)
    assert cb.is_allowed() is True


def test_record_failure_increments_count():
    cb, redis_mock = make_cb(CircuitState.CLOSED, failure_count=1)
    cb.record_failure()
    redis_mock.hset.assert_called()


def test_record_failure_opens_circuit_at_threshold():
    cb, redis_mock = make_cb(CircuitState.CLOSED, failure_count=2)
    cb.record_failure()
    call_args = redis_mock.hset.call_args
    mapping = call_args[1]["mapping"]
    assert mapping["state"] == CircuitState.OPEN.value


def test_record_success_in_half_open_increments_success():
    cb, redis_mock = make_cb(CircuitState.HALF_OPEN, success_count=0)
    cb.record_success()
    redis_mock.hset.assert_called()


def test_record_success_closes_circuit_at_threshold():
    cb, redis_mock = make_cb(CircuitState.HALF_OPEN, success_count=1)
    cb.record_success()
    call_args = redis_mock.hset.call_args
    mapping = call_args[1]["mapping"]
    assert mapping["state"] == CircuitState.CLOSED.value


def test_failure_in_half_open_reopens_circuit():
    cb, redis_mock = make_cb(CircuitState.HALF_OPEN, failure_count=0)
    cb.record_failure()
    call_args = redis_mock.hset.call_args
    mapping = call_args[1]["mapping"]
    assert mapping["state"] == CircuitState.OPEN.value
