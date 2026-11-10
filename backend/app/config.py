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


# Biến môi trường ghi đè giá trị mặc định; không cần tạo file .env.
settings = Settings()
