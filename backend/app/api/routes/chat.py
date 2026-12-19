import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.api.client_ip import guest_key
from app.api.dependencies import get_auth_engine, get_connection, require_chat_user, require_discord_bot
from app.api.errors import RETRIEVAL_ERRORS
from app.api.schemas.chat import (
    ChatRequest, ChatResponse, DiscordChatRequest, DiscordChatResponse,
    DiscordControlRequest, DiscordControlResponse,
)
from app.config import settings
from app.middleware import note_query
from app.rag.generator import ModelError
from app.services.admin_accounts import count_question
from app.services import auth_service, discord_control, guest_quota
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


@router.post("/chat/discord", response_model=DiscordChatResponse, dependencies=[Depends(require_discord_bot)])
def discord_chat(request: DiscordChatRequest, http_request: Request,
                 auth_db: Engine = Depends(get_auth_engine), connection: Connection = Depends(get_connection),
                 client: QdrantClient = Depends(get_client)) -> DiscordChatResponse:
    if request.guild_id != settings.discord_guild_id:
        raise HTTPException(status_code=403, detail="Discord server access denied")
    if settings.discord_bot_admin_only and auth_service.account_role("discord", request.discord_user_id) != "admin":
        raise HTTPException(status_code=403, detail="Discord bot is limited to configured administrators")
    try:
        state = discord_control.get_state(auth_db, request.guild_id)
        if not state.bot_enabled or request.chat_channel_id != state.chat_channel_id:
            raise HTTPException(status_code=423, detail="Discord input is disabled for this mode or channel")
        account = auth_service.discord_chat_account(auth_db, request.discord_user_id)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Discord chat access unavailable") from None
    if account and account["chat_blocked"]:
        raise HTTPException(status_code=403, detail="Chat access blocked")
    try:
        quota = guest_quota.consume_discord(request.discord_user_id)
    except guest_quota.RateLimitUnavailable:
        raise HTTPException(status_code=503, detail="Discord quota unavailable") from None
    if not quota.allowed:
        raise HTTPException(status_code=429, detail=quota.reason,
                            headers={"Retry-After": str(quota.retry_after)})
    if account:
        count_question(auth_db, int(account["user_id"]))
    note_query(http_request, request.query)
    with chat_measurement() as metrics:
        http_request.state.chat_metrics = metrics
        answer = _chat(request, http_request, connection, client)
    return DiscordChatResponse(**answer.model_dump(), discord_remaining=quota.remaining)


@router.get("/chat/discord/control", response_model=DiscordControlResponse,
            dependencies=[Depends(require_discord_bot)])
def discord_ask_status(guild_id: str, auth_db: Engine = Depends(get_auth_engine)) -> DiscordControlResponse:
    if guild_id != settings.discord_guild_id:
        raise HTTPException(status_code=403, detail="Discord server access denied")
    try:
        state = discord_control.get_state(auth_db, guild_id)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Discord ask control unavailable") from None
    return DiscordControlResponse.model_validate(state, from_attributes=True)


@router.post("/chat/discord/control", response_model=DiscordControlResponse,
             dependencies=[Depends(require_discord_bot)])
def discord_ask_control(request: DiscordControlRequest,
                        auth_db: Engine = Depends(get_auth_engine)) -> DiscordControlResponse:
    if request.guild_id != settings.discord_guild_id:
        raise HTTPException(status_code=403, detail="Discord server access denied")
    if auth_service.account_role("discord", request.discord_user_id) != "admin":
        raise HTTPException(status_code=403, detail="Discord bot administrator required")
    try:
        state = discord_control.control(auth_db, request.guild_id, request.action,
                                        request.target, request.channel_id)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Discord ask control unavailable") from None
    return DiscordControlResponse.model_validate(state, from_attributes=True)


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
