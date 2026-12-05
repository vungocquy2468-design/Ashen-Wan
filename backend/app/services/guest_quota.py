"""Hạn mức cho khách chưa đăng nhập: theo phút, theo ngày từng khách và tổng ngày mọi khách."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from app.config import settings
from app.storage.redis import rate_limit
from app.storage.redis.rate_limit import RateLimitUnavailable

# Cùng múi giờ với chat_usage: người dùng ở Việt Nam, ngày mới lúc 00:00 giờ Việt Nam.
TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")
MINUTE_TTL = 120
DAY_TTL = 48 * 3600
REASONS = ("guest_rate_limit", "guest_daily_limit", "guest_total_limit")

__all__ = ["QuotaResult", "RateLimitUnavailable", "consume"]


@dataclass(frozen=True)
class QuotaResult:
    allowed: bool
    reason: str | None = None
    retry_after: int = 0
    remaining: int | None = None  # Lượt còn hôm nay; None khi không giới hạn theo ngày.


def _seconds_to_midnight(now: datetime) -> int:
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, ceil((midnight - now).total_seconds()))


def consume(client_key: str, now: datetime | None = None) -> QuotaResult:
    """Tính một lượt cho khách nếu còn hạn mức; raise RateLimitUnavailable khi Redis lỗi."""
    now = (now or datetime.now(TIMEZONE)).astimezone(TIMEZONE)
    day = now.strftime("%Y%m%d")
    minute = int(now.timestamp() // 60)
    keys = [f"ashen:guest:min:{minute}:{client_key}", f"ashen:guest:day:{day}:{client_key}",
            f"ashen:guest:day:{day}:total"]
    limits = [settings.guest_per_minute, settings.guest_daily_limit, settings.guest_daily_total]
    blocked, counts = rate_limit.consume(keys, limits, [MINUTE_TTL, DAY_TTL, DAY_TTL])
    if blocked:
        retry = max(1, ceil(60 - now.timestamp() % 60)) if blocked == 1 else _seconds_to_midnight(now)
        return QuotaResult(False, REASONS[blocked - 1], retry, 0 if blocked > 1 else None)
    left = [limit - count for limit, count in zip(limits[1:], counts[1:]) if limit > 0]
    return QuotaResult(True, remaining=min(left) if left else None)
