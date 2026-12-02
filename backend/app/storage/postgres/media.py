"""Reviewed image mappings; database access only, no image decoding or network."""
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection

from app.storage.postgres.models import entities, entity_images

MUTABLE = ('caption', 'credit', 'rights_note', 'review_status')


def save_images(connection: Connection, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    keys = {(row['table_name'], row['entity_id']) for row in rows}
    owners = {(row['table_name'], row['entity_id']): row for row in connection.execute(
        select(entities).where(tuple_(entities.c.table_name, entities.c.entity_id).in_(keys))).mappings()}
    existing = {row['image_id']: row for row in connection.execute(
        select(entity_images).where(entity_images.c.image_id.in_([row['image_id'] for row in rows]))).mappings()}
    for row in rows:
        key = row['table_name'], row['entity_id']
        owner = owners.get(key)
        if owner is None or (owner['canonical_table'], owner['canonical_entity_id']) != key or owner['parent_entity_id']:
            raise ValueError('Image must reference an existing root entity')
        if owner['metadata'].get('source_url') != row['source_page_url']:
            raise ValueError('Image source does not match entity source')
        old = existing.get(row['image_id'])
        if old and any(old[field] != value for field, value in row.items() if field not in MUTABLE):
            raise ValueError('Immutable image mapping differs')
    statement = insert(entity_images).values(rows)
    connection.execute(statement.on_conflict_do_update(
        index_elements=['image_id'], set_={field: statement.excluded[field] for field in MUTABLE}))


def get_image(connection: Connection, image_id: str) -> dict[str, Any] | None:
    row = connection.execute(select(entity_images).where(
        entity_images.c.image_id == image_id, entity_images.c.review_status == 'approved')).mappings().first()
    return dict(row) if row else None


def find_images_for_entity(connection: Connection, table: str, entity_id: str) -> list[dict[str, Any]]:
    key, seen = (table, entity_id), set()
    for _ in range(9):
        if key in seen:
            return []
        seen.add(key)
        owner = connection.execute(select(entities).where(
            entities.c.table_name == key[0], entities.c.entity_id == key[1])).mappings().first()
        if owner is None:
            return []
        canonical = owner['canonical_table'], owner['canonical_entity_id']
        parent = owner['parent_table'], owner['parent_entity_id']
        if canonical != key:
            key = canonical
        elif owner['metadata'].get('record_role') == 'detail' and all(parent):
            key = parent
        else:
            rows = connection.execute(select(entity_images).where(
                entity_images.c.table_name == key[0], entity_images.c.entity_id == key[1],
                entity_images.c.review_status == 'approved').order_by(entity_images.c.image_id)).mappings()
            return [{**row, 'entity_name': owner['name']} for row in rows]
    return []
