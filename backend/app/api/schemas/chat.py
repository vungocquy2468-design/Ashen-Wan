from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.api.schemas.source import Source


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True,
                              json_schema_extra={"examples": [{"query": "Rosaria có thể giúp gì cho người chơi?"}]})

    query: str = Field(min_length=1, max_length=4000)
    limit: int = Field(default=5, ge=1, le=5)
    table_name: str | None = Field(default=None, min_length=1, max_length=64)


class ClarificationOption(BaseModel):
    name: str
    table_name: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    insufficient_evidence: bool
    mode: Literal["structured", "hybrid", "semantic"]
    warnings: list[str]
    needs_clarification: bool = False
    clarification_options: list[ClarificationOption] = Field(default_factory=list)
