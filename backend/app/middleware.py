"""Log mỗi lượt API: giờ, địa chỉ khách đã mở, mã khách, HTTP, trạng thái, thời gian, lượt agent, câu hỏi.

Log gồm:
- địa chỉ khách gõ vào trình duyệt (X-Forwarded-Host từ proxy web, hoặc Host): localhost, IP Wi-Fi hay IP Radmin;
- mã khách ngắn do web tạo cho mỗi trình duyệt (X-Visitor-Id);
- IP khách theo app.api.client_ip. Docker Desktop trên Windows thay IP thật bằng gateway (172.x),
  Docker trên Linux/VPS giữ IP thật; production che bớt IP.
"""
from collections.abc import Awaitable, Callable
import logging
import re
from time import perf_counter

from fastapi import Request, Response

from app.api.client_ip import masked_ip

logger = logging.getLogger("ashen_wan.access")
MAX_QUERY_CHARS = 120
# Header do client gửi: chỉ giữ ký tự an toàn để không chèn được dòng log giả.
UNSAFE = re.compile(r"[^\w.\-]")


def _header(request: Request, name: str, default: str = "-") -> str:
    return UNSAFE.sub("", request.headers.get(name, ""))[:40] or default


def setup_access_log() -> None:
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def note_query(request: Request, query: str) -> None:
    """Route chat gọi để dòng log kèm câu hỏi."""
    request.state.query = query if len(query) <= MAX_QUERY_CHARS else query[:MAX_QUERY_CHARS] + "…"


async def log_requests(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    start = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        seconds = perf_counter() - start
        host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "-").split(",")[0]
        host = UNSAFE.sub("", host.rsplit(":", 1)[0]) or "-"  # Bỏ cổng: chỉ cần biết vào qua mạng nào.
        query = getattr(request.state, "query", None)
        usage = f" requests={getattr(request.state, 'agent_requests', '?')}" if query is not None else ""
        if metrics := getattr(request.state, "chat_metrics", None):
            usage += (f" http_requests={metrics.http_requests} cache={metrics.cache}"
                      f" trace_id={metrics.trace_id}")
        logger.info("%-15s khách %-6s ip %-15s %s %s → %d (%.1fs)%s%s", host, _header(request, "x-visitor-id"),
                    masked_ip(request), request.method, request.url.path, status, seconds, usage, f'  "{query}"' if query else "")
