from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI

from app.api.router import router
from app.api.dependencies import engine
from app.config import settings
from app.middleware import log_requests, setup_access_log
from app.storage.qdrant.client import close_client


@asynccontextmanager
async def lifespan(_app: FastAPI):
    public_url = settings.api_public_url.rstrip("/")
    logging.getLogger("uvicorn.error").info("API docs: %s/docs", public_url)
    try:
        yield
    finally:
        engine.dispose()
        close_client()


setup_access_log()
# JSON measurements use the same visible terminal handler as access logs.
metrics_logger = logging.getLogger("ashen_wan.metrics")
metrics_logger.handlers = list(logging.getLogger("ashen_wan.access").handlers)
metrics_logger.setLevel(logging.INFO)
metrics_logger.propagate = False
app = FastAPI(title="Ashen Wan API", version="0.1.0", lifespan=lifespan)
app.middleware("http")(log_requests)
app.include_router(router)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Ashen Wan API", "docs": "/docs"}
