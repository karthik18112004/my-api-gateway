import logging
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from src.config.settings import settings
from src.services.redis_client import RedisClient
from src.services.rate_limiter import RateLimiter
from src.services.circuit_breaker import CircuitBreaker, CircuitBreakerOpenException
from src.routes.health_routes import router as health_router
from src.routes.proxy_routes import router as proxy_router

logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}'
)

app = FastAPI(title="Resilient API Gateway")

app.include_router(health_router)
app.include_router(proxy_router)
