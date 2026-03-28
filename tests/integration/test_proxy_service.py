import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient
import httpx


@pytest.fixture
def client():
    from src.main import app
    return TestClient(app)


def test_health_endpoint(client):
    with patch("src.routes.health_routes.RedisClient") as mock_redis_cls:
        mock_redis = MagicMock()
        mock_redis.ping.return_value = True
        mock_redis_cls.get_instance.return_value = mock_redis

        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


def test_proxy_rate_limited(client):
    with patch("src.services.proxy_service.rate_limiter") as mock_rl, \
         patch("src.services.proxy_service.circuit_breaker") as mock_cb:

        mock_rl.is_allowed.return_value = (False, 5)
        mock_cb.is_allowed.return_value = True

        response = client.get("/proxy/users")
        assert response.status_code == 429
        assert "Retry-After" in response.headers
        assert response.json()["error"] == "Too many requests, please try again later."


def test_proxy_circuit_open(client):
    from src.services.circuit_breaker import CircuitBreakerOpenException
    with patch("src.services.proxy_service.rate_limiter") as mock_rl, \
         patch("src.services.proxy_service.circuit_breaker") as mock_cb:

        mock_rl.is_allowed.return_value = (True, 0)
        mock_cb.is_allowed.side_effect = CircuitBreakerOpenException("Circuit OPEN")

        response = client.get("/proxy/users")
        assert response.status_code == 503
        assert response.json()["error"] == "Service temporarily unavailable due to circuit open."


def test_proxy_forwards_successfully(client):
    with patch("src.services.proxy_service.rate_limiter") as mock_rl, \
         patch("src.services.proxy_service.circuit_breaker") as mock_cb, \
         patch("httpx.AsyncClient") as mock_httpx:

        mock_rl.is_allowed.return_value = (True, 0)
        mock_cb.is_allowed.return_value = True

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = b'{"users": []}'
        mock_response.headers = {"content-type": "application/json"}

        mock_client_instance = AsyncMock()
        mock_client_instance.request = AsyncMock(return_value=mock_response)
        mock_httpx.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_httpx.return_value.__aexit__ = AsyncMock(return_value=None)

        response = client.get("/proxy/users")
        assert response.status_code == 200
        mock_cb.record_success.assert_called_once()


def test_proxy_records_failure_on_5xx(client):
    with patch("src.services.proxy_service.rate_limiter") as mock_rl, \
         patch("src.services.proxy_service.circuit_breaker") as mock_cb, \
         patch("httpx.AsyncClient") as mock_httpx:

        mock_rl.is_allowed.return_value = (True, 0)
        mock_cb.is_allowed.return_value = True

        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.content = b'{"error": "internal"}'
        mock_response.headers = {"content-type": "application/json"}

        mock_client_instance = AsyncMock()
        mock_client_instance.request = AsyncMock(return_value=mock_response)
        mock_httpx.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_httpx.return_value.__aexit__ = AsyncMock(return_value=None)

        response = client.get("/proxy/fail")
        assert response.status_code == 500
        mock_cb.record_failure.assert_called_once()


def test_proxy_records_failure_on_connection_error(client):
    with patch("src.services.proxy_service.rate_limiter") as mock_rl, \
         patch("src.services.proxy_service.circuit_breaker") as mock_cb, \
         patch("httpx.AsyncClient") as mock_httpx:

        mock_rl.is_allowed.return_value = (True, 0)
        mock_cb.is_allowed.return_value = True

        mock_client_instance = AsyncMock()
        mock_client_instance.request = AsyncMock(side_effect=httpx.ConnectError("Connection refused"))
        mock_httpx.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
        mock_httpx.return_value.__aexit__ = AsyncMock(return_value=None)

        response = client.get("/proxy/users")
        assert response.status_code == 502
        mock_cb.record_failure.assert_called_once()
