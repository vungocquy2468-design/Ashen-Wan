"""Log mỗi lượt gọi API thành một dòng: giờ, địa chỉ khách đã mở, mã khách, request, mã trả về, thời gian, câu hỏi.

Docker Desktop trên Windows không giữ IP thật của khách (mọi request đến từ gateway), nên log dùng:
- địa chỉ khách gõ vào trình duyệt (X-Forwarded-Host từ proxy web, hoặc Host): localhost, IP Wi-Fi hay IP Radmin;
- mã khách ngắn do web tạo cho mỗi trình duyệt (X-Visitor-Id).
"""
from collections.abc import Awaitable, Callable
import logging
import re
from time import perf_counter

from fastapi import Request, Response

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
        logger.info("%-15s khách %-6s %s %s → %d (%.1fs)%s", host, _header(request, "x-visitor-id"),
                    request.method, request.url.path, status, seconds, f'  "{query}"' if query else "")
