from fastapi import APIRouter, Request
from src.services.proxy_service import proxy_request

router = APIRouter()


@router.api_route("/proxy/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
async def proxy(request: Request, path: str):
    return await proxy_request(request, path)
