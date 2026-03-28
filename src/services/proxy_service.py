import logging
import httpx
from fastapi import Request
from fastapi.responses import Response, JSONResponse
from src.config.settings import settings
from src.services.redis_client import RedisClient
from src.services.rate_limiter import RateLimiter
from src.services.circuit_breaker import CircuitBreaker, CircuitBreakerOpenException

logger = logging.getLogger(__name__)

redis_client = RedisClient.get_instance()
rate_limiter = RateLimiter(redis_client)
circuit_breaker = CircuitBreaker(redis_client)


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host


async def proxy_request(request: Request, path: str) -> Response:
    client_ip = get_client_ip(request)
    logger.info(f"Incoming request: {request.method} /{path} from {client_ip}")

    # Rate limiting check
    allowed, retry_after = rate_limiter.is_allowed(client_ip)
    if not allowed:
        return JSONResponse(
            status_code=429,
            content={"error": "Too many requests, please try again later."},
            headers={"Retry-After": str(retry_after)}
        )

    # Circuit breaker check
    try:
        circuit_breaker.is_allowed()
    except CircuitBreakerOpenException:
        logger.warning(f"Circuit OPEN - rejecting request from {client_ip}")
        return JSONResponse(
            status_code=503,
            content={"error": "Service temporarily unavailable due to circuit open."}
        )

    # Forward the request upstream
    upstream_url = f"{settings.UPSTREAM_URL}/{path}"
    headers = dict(request.headers)
    headers["X-Forwarded-For"] = client_ip

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            body = await request.body()
            upstream_response = await client.request(
                method=request.method,
                url=upstream_url,
                headers=headers,
                content=body,
                params=request.query_params
            )

        if upstream_response.status_code >= 500:
            circuit_breaker.record_failure()
        else:
            circuit_breaker.record_success()

        logger.info(f"Upstream responded {upstream_response.status_code} for {request.method} /{path}")
        return Response(
            content=upstream_response.content,
            status_code=upstream_response.status_code,
            headers=dict(upstream_response.headers),
            media_type=upstream_response.headers.get("content-type")
        )

    except (httpx.ConnectError, httpx.TimeoutException) as e:
        logger.error(f"Upstream unreachable: {e}")
        circuit_breaker.record_failure()
        return JSONResponse(
            status_code=502,
            content={"error": "Upstream service is unreachable."}
        )
