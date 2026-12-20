"""Nhận diện khách cho hạn mức: IP thật sau các proxy đã khai, hoặc mã trình duyệt.

Mỗi proxy nối địa chỉ nó thấy vào CUỐI X-Forwarded-For; phần đầu do client tự gửi được nên không tin.
Xem docs/authentication/guest-quota.md.
"""
from ipaddress import IPv4Address, IPv6Address, IPv6Network, ip_address
import re

from fastapi import Request

from app.config import settings

VISITOR_ID = re.compile(r"[0-9a-f]{6}")


def _parse(value: str) -> IPv4Address | IPv6Address | None:
    try:
        address = ip_address(value.strip())
    except ValueError:
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


def client_ip(request: Request) -> str:
    """IPv4, hoặc dải /64 với IPv6 (một nhà/thiết bị thường có cả dải); '-' khi không xác định."""
    value = ""
    if settings.client_ip_header:
        value = request.headers.get(settings.client_ip_header, "")
    elif settings.trusted_proxy_hops:
        forwarded = [part for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
        if len(forwarded) >= settings.trusted_proxy_hops:
            value = forwarded[-settings.trusted_proxy_hops]
    address = _parse(value) or _parse(request.client.host if request.client else "")
    if address is None:
        return "-"
    if isinstance(address, IPv6Address):
        return str(IPv6Network(f"{address}/64", strict=False))
    return str(address)


def guest_key(request: Request) -> str:
    """Khóa đếm hạn mức khách; mã trình duyệt sai định dạng thì quay về IP."""
    if settings.guest_client_key == "visitor":
        visitor = request.headers.get("x-visitor-id", "").lower()
        if VISITOR_ID.fullmatch(visitor):
            return "v:" + visitor
    return "ip:" + client_ip(request)


def masked_ip(request: Request) -> str:
    """IP cho log: đầy đủ khi phát triển; production che bớt vì IP công cộng là dữ liệu cá nhân."""
    value = client_ip(request)
    if settings.auth_mode != "production" or value == "-":
        return value
    if "." in value:
        return ".".join(value.split(".")[:2] + ["x", "x"])
    return ":".join(value.split(":")[:2]) + ":…"
