import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection, Engine

from app.api.client_ip import guest_key
from app.api.dependencies import get_auth_engine, get_connection, require_chat_user
from app.api.errors import RETRIEVAL_ERRORS
from app.api.schemas.chat import ChatRequest, ChatResponse
from app.middleware import note_query
from app.rag.generator import ModelError
from app.services.admin_accounts import count_question
from app.services import guest_quota
from app.services.chat_service import answer_question
from app.storage.qdrant.client import get_client
from app.telemetry import chat_measurement

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request, user: dict | None = Depends(require_chat_user),
         auth_db: Engine = Depends(get_auth_engine), connection: Connection = Depends(get_connection),
         client: QdrantClient = Depends(get_client)) -> ChatResponse:
    note_query(http_request, request.query)
    # Đếm mọi câu đã qua kiểm quyền và body hợp lệ, kể cả cache hit hoặc lỗi model: đó là lượt người dùng hỏi.
    # Khách không có tài khoản nên không có dòng chat_usage; khách bị giới hạn trước khi tốn token.
    remaining = None
    if user:
        count_question(auth_db, int(user['user_id']))
    else:
        remaining = _consume_guest_quota(http_request)
    with chat_measurement() as metrics:
        http_request.state.chat_metrics = metrics
        answer = _chat(request, http_request, connection, client)
    answer.guest_remaining = remaining
    return answer


def _consume_guest_quota(http_request: Request) -> int | None:
    try:
        result = guest_quota.consume(guest_key(http_request))
    except guest_quota.RateLimitUnavailable:
        # Không đếm được thì không cho khách tiêu token; tài khoản không đi qua đây.
        logger.warning("Guest quota unavailable")
        raise HTTPException(status_code=503, detail="Guest chat unavailable") from None
    if not result.allowed:
        raise HTTPException(status_code=429, detail=result.reason,
                            headers={"Retry-After": str(result.retry_after)})
    return result.remaining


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
