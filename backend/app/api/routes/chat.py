import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.dependencies import get_connection, require_chat_user
from app.api.errors import RETRIEVAL_ERRORS
from app.api.schemas.chat import ChatRequest, ChatResponse
from app.middleware import note_query
from app.rag.generator import ModelError
from app.services.chat_service import answer_question
from app.storage.qdrant.client import get_client
from app.telemetry import chat_measurement

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(require_chat_user)])
def chat(request: ChatRequest, http_request: Request, connection: Connection = Depends(get_connection),
         client: QdrantClient = Depends(get_client)) -> ChatResponse:
    note_query(http_request, request.query)
    with chat_measurement() as metrics:
        http_request.state.chat_metrics = metrics
        return _chat(request, http_request, connection, client)


def _chat(request: ChatRequest, http_request: Request, connection: Connection,
          client: QdrantClient) -> ChatResponse:
    try:
        answer = answer_question(connection, client, request.query, request.limit, request.table_name,
                                 history=[turn.model_dump() for turn in request.history],
                                 **({"use_cache": False} if not request.use_cache else {}))
        http_request.state.agent_requests = answer.requests
        answer.http_requests = http_request.state.chat_metrics.http_requests
        return answer
    except ModelError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except RETRIEVAL_ERRORS as error:
        logger.warning("Chat retrieval unavailable: %s", type(error).__name__)
        raise HTTPException(status_code=503, detail="Retrieval unavailable; check model cache and databases") from None
