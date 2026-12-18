"""POST /api/chat: giao câu hỏi cho agent, rồi dựng response từ câu trả lời cuối của agent.

Agent (rag/agent/loop.py) tự quyết tra gì và trả lời ra sao. Service không đoán ý câu hỏi; nó chỉ
truyền ngân sách, đối chiếu trích dẫn (rag/agent/answer.py) và đổi kết quả thành ChatResponse.
"""
from collections.abc import Mapping, Sequence

from qdrant_client import QdrantClient
from sqlalchemy.engine import Connection

from app.api.schemas.chat import MAX_HISTORY_TURNS, ChatResponse
from app.api.schemas.source import Source
from app.config import settings
from app.rag.agent.answer import check_answer
from app.rag.agent.loop import AgentRun, run_agent
from app.rag.agent.tools import SOURCE_TEXT_CHARS, ToolContext
from app.services.chat_cache import answer_cached
from app.services.answer_images import images_for_sources
from app.telemetry import chat_measurement, event

INSUFFICIENT = ("Chưa tìm được thông tin có nguồn xác minh để trả lời câu hỏi này. "
                "Bạn có thể ghi rõ tên đối tượng và điều muốn biết không?")
# Agent có trả lời nhưng không trích dẫn nào khớp nguyên văn bằng chứng: lỗi trích dẫn, không phải thiếu dữ liệu.
UNVERIFIED = "Không xác minh được nguồn cho câu trả lời nên Ashen Wan không đưa ra. Hãy thử hỏi lại."
DROPPED_NOTE = "Đã bỏ trích dẫn không khớp nguyên văn bằng chứng"
MAX_SOURCE_CHARS = SOURCE_TEXT_CHARS
MAX_HISTORY_ANSWER_CHARS = 1500
MAX_ANSWER_ATTEMPTS = 2  # Một lần chạy ban đầu và chỉ một lần bắt đầu lại khi thiếu bằng chứng.
SOURCE_KEYS = ("chunk_id", "table_name", "entity_id", "entity_name", "source_url")


def recent_history(history: Sequence[Mapping[str, str]] | None) -> list[dict[str, str]]:
    """Tối đa 2 lượt gần nhất, đáp án cắt ngắn để prompt gọn."""
    return [{"question": turn["question"], "answer": turn.get("answer", "")[:MAX_HISTORY_ANSWER_CHARS]}
            for turn in (history or [])[-MAX_HISTORY_TURNS:]]


def answer_question(connection: Connection, client: QdrantClient | None, query: str, limit: int = 5,
                    table_name: str | None = None, *,
                    history: Sequence[Mapping[str, str]] | None = None, use_cache: bool = True) -> ChatResponse:
    recent = recent_history(history)
    with chat_measurement() as metrics:
        answer = answer_cached(lambda: _generate_answer(connection, client, query, limit, table_name, history=recent),
                               query, recent, table_name, limit, use_cache=use_cache)
        answer.http_requests = metrics.http_requests
        return answer


def _generate_answer(connection: Connection, client: QdrantClient | None, query: str, limit: int = 5,
                     table_name: str | None = None, *,
                     history: Sequence[Mapping[str, str]] | None = None) -> ChatResponse:
    """table_name: bộ lọc mặc định cho công cụ search. limit giữ cho tương thích API cũ: số nguồn do
    agent tự chọn (tối đa 10 trích dẫn)."""
    requests, steps = 0, []
    ctx = ToolContext(connection, client, table_name)
    for attempt in range(MAX_ANSWER_ATTEMPTS):
        run = run_agent(ctx, query, recent_history(history),
                        max_rounds=settings.agent_max_rounds, max_calls=settings.agent_max_tool_calls)
        requests += run.requests
        steps.extend(run.steps)
        answer = _answer_from_run(connection, run)
        # Chào hỏi và câu hỏi cần người dùng làm rõ không được coi là tra cứu thất bại.
        if not answer.insufficient_evidence or answer.needs_clarification:
            break
        if attempt + 1 < MAX_ANSWER_ATTEMPTS:
            event("agent_restart", reason="missing_information_or_sources", attempt=attempt + 2)
            ctx = ToolContext(connection, client, table_name,
                              restart_reason="invalid_citation" if answer.unverified else "no_sources")
    return answer.model_copy(update={"requests": requests, "steps": steps,
                                     "needs_clarification": answer.needs_clarification or answer.insufficient_evidence})


def _answer_from_run(connection: Connection, run: AgentRun) -> ChatResponse:
    final, base = run.final, {"mode": "agentic", "requests": run.requests, "steps": run.steps}
    if final.status == "direct":
        return ChatResponse(answer=final.answer, sources=[], insufficient_evidence=False, warnings=[], **base)
    if final.status == "clarify":
        return ChatResponse(answer=final.answer, sources=[], insufficient_evidence=True,
                            needs_clarification=True, warnings=[], **base)
    checked = check_answer(final, run.evidence)
    warnings = [f"{DROPPED_NOTE} ({checked.dropped})"] if checked.dropped else []
    if final.status == "insufficient":
        return ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, warnings=warnings, **base)
    if checked.missing_reference:
        warnings.append("Thiếu nguồn cho một phần câu trả lời hoặc một bên so sánh.")
    if not checked.sources or checked.missing_reference:
        return ChatResponse(answer=UNVERIFIED, sources=[], insufficient_evidence=True, unverified=True,
                            warnings=warnings, **base)
    if not checked.answer:
        return ChatResponse(answer=INSUFFICIENT, sources=[], insufficient_evidence=True, warnings=warnings, **base)
    if checked.missing_numbers:
        warnings.append("Cần đối chiếu lại số liệu với nguồn trích dẫn.")
    if checked.unmarked:
        warnings.append(f"Có {checked.unmarked} nguồn chưa được đánh dấu trong câu trả lời.")
    if any(not item.get("text_vi") for item in checked.sources):
        warnings.append("Một số nguồn chưa có bản dịch tiếng Việt.")
    sources = [Source(id=index, **{key: item[key] for key in SOURCE_KEYS}, text=item["text"][:MAX_SOURCE_CHARS],
                      text_vi=item.get("text_vi", ""))
               for index, item in enumerate(checked.sources, 1)]
    return ChatResponse(answer=checked.answer, sources=sources, insufficient_evidence=False,
                        stats=checked.stats, warnings=warnings, images=images_for_sources(connection, sources), **base)
