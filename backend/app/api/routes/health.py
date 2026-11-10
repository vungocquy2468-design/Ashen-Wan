import asyncio

from fastapi import APIRouter, Response

from app.storage.postgres.connection import check_connection as check_postgres
from app.storage.qdrant.client import check_connection as check_qdrant
from app.storage.redis.client import check_connection as check_redis

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/connections")
async def connections(response: Response) -> dict[str, object]:
    checks = {
        "postgresql": check_postgres,
        "qdrant": check_qdrant,
        "redis": check_redis,
    }
    # Chạy song song, giới hạn 3 giây mỗi dịch vụ.
    results = await asyncio.gather(
        *(asyncio.wait_for(check(), timeout=3) for check in checks.values()),
        return_exceptions=True,
    )
    services = {
        name: "error" if isinstance(result, BaseException) else "ok"
        for name, result in zip(checks, results)
    }

    healthy = all(value == "ok" for value in services.values())
    response.status_code = 200 if healthy else 503
    return {"status": "ok" if healthy else "error", "services": services}
