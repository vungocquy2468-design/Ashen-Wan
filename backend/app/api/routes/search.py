import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.dependencies import get_connection
from app.api.errors import RETRIEVAL_ERRORS
from app.rag.retriever import retrieve
from app.storage.qdrant.client import get_client

router = APIRouter(tags=["search"])
logger = logging.getLogger(__name__)


@router.get("/search")
def search(
    query: str = Query(..., min_length=1, max_length=4000),
    limit: int = Query(5, ge=1, le=20),
    table_name: str | None = Query(None, min_length=1, max_length=64),
    connection: Connection = Depends(get_connection),
    client: QdrantClient = Depends(get_client),
) -> dict:
    query = query.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Query must not be blank")
    try:
        return retrieve(connection, client, query, limit, table_name)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except RETRIEVAL_ERRORS as error:
        logger.warning("Semantic search unavailable: %s", type(error).__name__)
        raise HTTPException(status_code=503, detail="Semantic search unavailable; check model cache and vector index") from error
