import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.dependencies import get_connection
from app.api.errors import RETRIEVAL_ERRORS
from app.api.schemas.chat import ChatRequest, ChatResponse
from app.middleware import note_query
from app.rag.generator import GeminiError
from app.services.chat_service import answer_question
from app.storage.qdrant.client import get_client

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request, connection: Connection = Depends(get_connection),
         client: QdrantClient = Depends(get_client)) -> ChatResponse:
    note_query(http_request, request.query)
    try:
        return answer_question(connection, client, request.query, request.limit, request.table_name,
                               history=[turn.model_dump() for turn in request.history])
    except GeminiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except RETRIEVAL_ERRORS as error:
        logger.warning("Chat retrieval unavailable: %s", type(error).__name__)
        raise HTTPException(status_code=503, detail="Retrieval unavailable; check model cache and databases") from None
