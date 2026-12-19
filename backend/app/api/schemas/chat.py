from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.schemas.source import Source
from app.api.schemas.image import AnswerImage


MAX_HISTORY_TURNS = 2


class HistoryTurn(BaseModel):
    """Một lượt trước trong cùng phiên chat; chỉ dùng để hiểu câu hỏi tiếp, không phải bằng chứng."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=4000)
    answer: str = Field(default="", max_length=12000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True,
                              json_schema_extra={"examples": [{"query": "Rosaria có thể giúp gì cho người chơi?"}]})

    query: str = Field(min_length=1, max_length=4000)
    limit: int = Field(default=5, ge=1, le=5)
    table_name: str | None = Field(default=None, min_length=1, max_length=64)
    # Tối đa 2 lượt gần nhất, cũ trước mới sau.
    history: list[HistoryTurn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    use_cache: bool = True  # False: evaluate fresh answers without reading or populating cache.


class DiscordChatRequest(ChatRequest):
    guild_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    discord_user_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    # Omitted for slash commands. Ordinary messages must identify their channel.
    chat_channel_id: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,19}$")


class DiscordControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    guild_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    discord_user_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    action: Literal["on", "off", "status"]
    target: Literal["bot", "ask"] = "bot"
    channel_id: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,19}$")

    @model_validator(mode="after")
    def validate_channel(self) -> Self:
        if (self.target == "ask" and self.action == "off") != (self.channel_id is not None):
            raise ValueError("Specify channel_id only when switching to ordinary messages")
        return self


class DiscordControlResponse(BaseModel):
    bot_enabled: bool
    ask_enabled: bool
    chat_channel_id: str | None


class ClarificationOption(BaseModel):
    name: str
    table_name: str


class StatRow(BaseModel):
    """Một dòng bảng chỉ số agent chọn hiển thị; số đọc thẳng từ bảng facts (không qua OpenAI)."""
    entity: str
    table: str
    level: str
    infusion: str
    attributes: dict[str, str]  # nhãn -> giá trị, giữ thứ tự hiển thị
    source_url: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    insufficient_evidence: bool
    # agentic: agent (OpenAI) tự chọn công cụ tra cứu. structured/hybrid/semantic: các giá trị cũ, giữ cho client.
    mode: Literal["structured", "hybrid", "semantic", "agentic"]
    warnings: list[str]
    needs_clarification: bool = False
    # Agent đã trả lời nhưng không trích dẫn nào khớp bằng chứng (khác với dữ liệu thật sự thiếu).
    unverified: bool = False
    clarification_options: list[ClarificationOption] = Field(default_factory=list)
    stats: list[StatRow] = Field(default_factory=list)
    requests: int = 0  # Tổng lượt agent: cache hit 0, tối đa 3/lần chạy, hai lần chạy nên tối đa 6/câu hỏi.
    steps: list[str] = Field(default_factory=list)  # Công cụ agent đã gọi, theo thứ tự.
    http_requests: int = 0  # Lần thử HTTP transport OpenAI, kể cả retry/lỗi kết nối.
    cache_hit: bool = False
    images: list[AnswerImage] = Field(default_factory=list, max_length=10)
    guest_remaining: int | None = None  # Khách: lượt còn hôm nay; tài khoản hoặc không giới hạn: None.

    @model_validator(mode='after')
    def check_image_sources(self) -> Self:
        if not self.images:
            return self
        source_ids = [source.id for source in self.sources]
        if (not source_ids or self.insufficient_evidence or self.unverified or self.needs_clarification
                or len(set(source_ids)) != len(source_ids)):
            raise ValueError('Images require checked answer sources')
        if len({image.image_id for image in self.images}) != len(self.images):
            raise ValueError('Duplicate response images')
        for image in self.images:
            if image.source_ids != [value for value in source_ids if value in image.source_ids]:
                raise ValueError('Image source IDs must reference sources in response order')
        return self


class DiscordChatResponse(ChatResponse):
    discord_remaining: int | None = None
