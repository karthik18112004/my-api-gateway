from fastapi import APIRouter
from fastapi.responses import JSONResponse
from src.services.redis_client import RedisClient

router = APIRouter()


@router.get("/health")
async def health_check():
    try:
        redis = RedisClient.get_instance()
        redis.ping()
        redis_status = "healthy"
    except Exception:
        redis_status = "unhealthy"

    return JSONResponse(
        status_code=200,
        content={"status": "healthy", "redis": redis_status}
    )
