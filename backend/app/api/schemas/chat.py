from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.api.schemas.source import Source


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


class ClarificationOption(BaseModel):
    name: str
    table_name: str


class StatRow(BaseModel):
    """Một dòng bảng chỉ số, đọc thẳng từ bảng facts (không qua Gemini)."""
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
    # agentic: câu phức, planner bằng code đã gom thêm bằng chứng cho từng đối tượng/bước.
    mode: Literal["structured", "hybrid", "semantic", "agentic"]
    warnings: list[str]
    needs_clarification: bool = False
    clarification_options: list[ClarificationOption] = Field(default_factory=list)
    stats: list[StatRow] = Field(default_factory=list)
