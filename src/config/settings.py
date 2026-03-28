import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PORT: int = int(os.getenv("PORT", 5000))

    # Redis
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))

    # Upstream
    UPSTREAM_URL: str = os.getenv("UPSTREAM_URL", "http://localhost:5001")

    # Rate Limiting (Token Bucket)
    RATE_LIMIT_CAPACITY: int = int(os.getenv("RATE_LIMIT_CAPACITY", 100))
    RATE_LIMIT_REFILL_RATE: float = float(os.getenv("RATE_LIMIT_REFILL_RATE", 10))

    # Circuit Breaker
    CIRCUIT_BREAKER_FAILURE_THRESHOLD: int = int(os.getenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", 5))
    CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS: int = int(os.getenv("CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS", 30))
    CIRCUIT_BREAKER_HALF_OPEN_SUCCESS_THRESHOLD: int = int(os.getenv("CIRCUIT_BREAKER_HALF_OPEN_SUCCESS_THRESHOLD", 2))

    class Config:
        env_file = ".env"


settings = Settings()
