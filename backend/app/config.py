from pathlib import Path
import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    api_public_url: str = "http://localhost:28000"
    media_dir: Path = Path(__file__).resolve().parents[2] / "data" / "media"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=25432, ge=1, le=65535)
    postgres_db: str = "ashen_wan"
    postgres_user: str = "ashen_wan"
    postgres_password: SecretStr = SecretStr("123456")
    qdrant_url: str = "http://127.0.0.1:26333"
    redis_url: str = "redis://127.0.0.1:26379/0"
    chat_cache_enabled: bool = True
    chat_cache_ttl_seconds: int = Field(default=600, ge=1, le=86400)
    # Bump after replacing source data or reindexing; TTL bounds residual staleness.
    chat_cache_version: str = Field(default="1", min_length=1, max_length=80)
    openai_api_key: SecretStr = SecretStr("")
    openai_model: str = Field(default="gpt-6-luna", min_length=1)
    openai_reasoning_effort: Literal["none", "low", "medium", "high", "xhigh", "max"] = "low"
    openai_max_output_tokens: int = Field(default=16384, ge=1, le=128000)
    # Mỗi lần chạy agent tối đa 3 lượt; service cho bắt đầu lại một lần nếu thiếu bằng chứng.
    # và số công cụ tối đa được chạy trong một lượt.
    agent_max_rounds: int = Field(default=3, ge=1, le=3)
    agent_max_tool_calls: int = Field(default=4, ge=1, le=8)
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"
    embedding_revision: str = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
    embedding_cache_dir: Path = Path(__file__).resolve().parents[2] / "models" / "huggingface"
    embedding_device: str = "auto"
    embedding_dimensions: int = Field(default=1024, ge=1)
    embedding_max_tokens: int = Field(default=2048, ge=128, le=32768)
    embedding_batch_size: int = Field(default=16, ge=1, le=64)
    qdrant_collection: str = "ashen_chunks_qwen3_v2"
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    google_redirect_uri: str = ""
    discord_client_id: str = ""
    discord_client_secret: SecretStr = SecretStr("")
    discord_redirect_uri: str = ""
    admin_discord_ids: str = Field(default="", max_length=4096)
    discord_guild_id: str = ""
    discord_bot_api_key: SecretStr = SecretStr("")
    discord_bot_admin_only: bool = True
    # Discord: 0 leaves the corresponding question limit disabled.
    discord_bot_per_minute: int = Field(default=0, ge=0, le=1000)
    discord_bot_daily_limit: int = Field(default=0, ge=0, le=100000)
    discord_bot_daily_total: int = Field(default=0, ge=0, le=1000000)
    auth_public_origin: str = "http://localhost:25173"
    auth_mode: Literal["development", "production"] = "development"
    auth_cookie_secure: bool = False
    # Chat không cần đăng nhập (cho máy vào bằng IP Wi-Fi/Radmin, nơi Google/Discord không đăng nhập được).
    # Khách không bị khóa riêng từng người được; tắt cờ này để chặn toàn bộ khách.
    guest_chat_enabled: bool = False
    # Hạn mức khách (0 = không giới hạn loại đó), xem docs/authentication/guest-quota.md.
    guest_per_minute: int = Field(default=3, ge=0, le=1000)
    guest_daily_limit: int = Field(default=10, ge=0, le=100000)
    guest_daily_total: int = Field(default=100, ge=0, le=1000000)
    # visitor: Docker Desktop trên Windows thay IP khách bằng gateway nên đếm theo mã trình duyệt.
    guest_client_key: Literal["ip", "visitor"] = "ip"
    # Số proxy của mình đứng trước backend (local: Vite = 1). Đặt sai số là đếm nhầm hoặc bị giả IP.
    trusted_proxy_hops: int = Field(default=1, ge=0, le=5)
    # Ví dụ CF-Connecting-IP; chỉ đặt khi máy chủ chặn mọi kết nối không qua proxy đó.
    client_ip_header: str = Field(default="", max_length=64, pattern=r"^[A-Za-z0-9-]*$")
    auth_session_ttl_seconds: int = Field(default=604800, ge=3600, le=2592000)

    @field_validator("admin_discord_ids")
    @classmethod
    def validate_admin_discord_ids(cls, value: str) -> str:
        if not value.strip():
            return ""
        ids = [subject.strip() for subject in value.split(",")]
        if any(not re.fullmatch(r"[1-9][0-9]{0,19}", subject)
               or int(subject) > 2**64 - 1 for subject in ids):
            raise ValueError("ADMIN_DISCORD_IDS must contain comma-separated Discord user IDs")
        return ",".join(ids)

    @field_validator("discord_bot_api_key")
    @classmethod
    def validate_discord_bot_key(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if secret and not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", secret):
            raise ValueError("DISCORD_BOT_API_KEY must contain 32–256 URL-safe characters")
        return value

    @model_validator(mode="after")
    def validate_discord_bot_guild(self):
        if self.discord_bot_api_key.get_secret_value() and (
            not re.fullmatch(r"[1-9][0-9]{0,19}", self.discord_guild_id)
            or int(self.discord_guild_id) > 2**64 - 1
        ):
            raise ValueError("DISCORD_GUILD_ID must be a valid server ID when the bot is enabled")
        return self

    @model_validator(mode="after")
    def validate_auth_origin(self):
        origin = urlsplit(self.auth_public_origin)
        if (origin.scheme not in {"http", "https"} or not origin.hostname or origin.username
                or origin.password or origin.query or origin.fragment or origin.path not in {"", "/"}
                or origin.port == 0):
            raise ValueError("AUTH_PUBLIC_ORIGIN must be an HTTP(S) origin without a path")
        local = origin.hostname in {"localhost", "127.0.0.1", "::1"}
        if origin.scheme == "http" and (not local or self.auth_mode == "production" or self.auth_cookie_secure):
            raise ValueError("HTTP auth is allowed only on localhost in development")
        if origin.scheme == "https" and not self.auth_cookie_secure:
            raise ValueError("HTTPS auth requires AUTH_COOKIE_SECURE=true")
        self.auth_public_origin = self.auth_public_origin.rstrip("/")
        if self.google_redirect_uri and self.google_redirect_uri != self.google_callback_url:
            raise ValueError("GOOGLE_REDIRECT_URI must match AUTH_PUBLIC_ORIGIN and the Google callback route")
        if self.discord_redirect_uri and self.discord_redirect_uri != self.discord_callback_url:
            raise ValueError("DISCORD_REDIRECT_URI must match AUTH_PUBLIC_ORIGIN and the Discord callback route")
        return self

    @property
    def google_callback_url(self) -> str:
        return self.auth_public_origin + "/api/auth/google/callback"

    @property
    def google_auth_enabled(self) -> bool:
        return bool(self.google_client_id.strip() and self.google_client_secret.get_secret_value().strip())

    @property
    def discord_callback_url(self) -> str:
        return self.auth_public_origin + "/api/auth/discord/callback"

    @property
    def discord_auth_enabled(self) -> bool:
        return bool(self.discord_client_id.strip() and self.discord_client_secret.get_secret_value().strip())

    @property
    def auth_session_cookie(self) -> str:
        return "__Host-ashen_session" if self.auth_cookie_secure else "ashen_session"

    @property
    def auth_flow_cookie(self) -> str:
        return "__Host-ashen_oauth" if self.auth_cookie_secure else "ashen_oauth"


# Python đọc biến môi trường; Compose truyền cấu hình OpenAI từ .env.
settings = Settings()
