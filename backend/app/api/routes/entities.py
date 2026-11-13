from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.engine import Connection

from app.api.dependencies import get_connection
from app.storage.postgres.repositories import get_entity_details, search_entities

router = APIRouter(prefix="/entities", tags=["entities"])


@router.get("")
def search(
    name: str = Query(..., min_length=1, max_length=200),
    table_name: str | None = Query(None, min_length=1, max_length=64),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    connection: Connection = Depends(get_connection),
) -> dict:
    name = name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name must not be blank")
    return search_entities(connection, name, table_name, limit, offset)


@router.get("/{table_name}/{entity_id}")
def detail(
    table_name: str = Path(..., min_length=1, max_length=64),
    entity_id: str = Path(..., min_length=1, max_length=128),
    chunks_limit: int = Query(20, ge=1, le=100),
    chunks_offset: int = Query(0, ge=0),
    relations_limit: int = Query(20, ge=1, le=100),
    relations_offset: int = Query(0, ge=0),
    connection: Connection = Depends(get_connection),
) -> dict:
    result = get_entity_details(connection, table_name, entity_id, chunks_limit, chunks_offset,
                                relations_limit, relations_offset)
    if result is None:
        raise HTTPException(status_code=404, detail="Entity not found")
    return result
