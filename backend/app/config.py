from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    api_public_url: str = "http://localhost:28000"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=25432, ge=1, le=65535)
    postgres_db: str = "ashen_wan"
    postgres_user: str = "ashen_wan"
    postgres_password: SecretStr = SecretStr("123456")
    qdrant_url: str = "http://127.0.0.1:26333"
    redis_url: str = "redis://127.0.0.1:26379/0"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", min_length=1)
    # Dự phòng khi model chính trả 429/503; để trống để tắt.
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    # Câu phức (so sánh, xếp hạng, nhiều bước) chạy planner bằng code trước khi gọi Gemini; vẫn 1 request.
    agentic_chat: bool = True
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"
    embedding_revision: str = "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3"
    embedding_cache_dir: Path = Path(__file__).resolve().parents[2] / "models" / "huggingface"
    embedding_device: str = "auto"
    embedding_dimensions: int = Field(default=1024, ge=1)
    embedding_max_tokens: int = Field(default=2048, ge=128, le=32768)
    embedding_batch_size: int = Field(default=16, ge=1, le=64)
    qdrant_collection: str = "ashen_chunks_qwen3_v1"


# Python đọc biến môi trường; Compose truyền cấu hình Gemini từ .env.
settings = Settings()
