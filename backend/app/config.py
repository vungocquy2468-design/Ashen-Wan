from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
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
    qdrant_collection: str = "ashen_chunks_qwen3_v1"


# Python đọc biến môi trường; Compose truyền cấu hình OpenAI từ .env.
settings = Settings()
