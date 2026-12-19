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
__all__ = ["QuotaResult", "RateLimitUnavailable", "consume", "consume_discord"]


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
    return _consume("guest", client_key,
                    [settings.guest_per_minute, settings.guest_daily_limit, settings.guest_daily_total], now)


def consume_discord(user_id: str, now: datetime | None = None) -> QuotaResult:
    limits = [settings.discord_bot_per_minute, settings.discord_bot_daily_limit, settings.discord_bot_daily_total]
    if not any(limits):
        return QuotaResult(True)
    return _consume("discord", user_id, limits, now)


def _consume(namespace: str, client_key: str, limits: list[int], now: datetime | None) -> QuotaResult:
    now = (now or datetime.now(TIMEZONE)).astimezone(TIMEZONE)
    day = now.strftime("%Y%m%d")
    minute = int(now.timestamp() // 60)
    prefix = f"ashen:{namespace}"
    keys = [f"{prefix}:min:{minute}:{client_key}", f"{prefix}:day:{day}:{client_key}",
            f"{prefix}:day:{day}:total"]
    blocked, counts = rate_limit.consume(keys, limits, [MINUTE_TTL, DAY_TTL, DAY_TTL])
    if blocked:
        retry = max(1, ceil(60 - now.timestamp() % 60)) if blocked == 1 else _seconds_to_midnight(now)
        reason = ("rate_limit", "daily_limit", "total_limit")[blocked - 1]
        return QuotaResult(False, f"{namespace}_{reason}", retry, 0 if blocked > 1 else None)
    left = [limit - count for limit, count in zip(limits[1:], counts[1:]) if limit > 0]
    return QuotaResult(True, remaining=min(left) if left else None)
