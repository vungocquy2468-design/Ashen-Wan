from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI

from app.api.router import router

@asynccontextmanager
async def lifespan(_app: FastAPI):
    public_url = os.getenv("API_PUBLIC_URL", "http://localhost:28000").rstrip("/")
    logging.getLogger("uvicorn.error").info("API docs: %s/docs", public_url)
    yield


app = FastAPI(title="Ashen Wan API", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Ashen Wan API", "docs": "/docs"}
