from pydantic import BaseModel


class Source(BaseModel):
    id: int
    chunk_id: str
    table_name: str
    entity_id: str
    entity_name: str
    source_url: str
    text: str
    text_vi: str = ""
