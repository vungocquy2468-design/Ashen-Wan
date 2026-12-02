"""Attach reviewed assets to checked sources without changing the agent's choices."""
from collections.abc import Sequence

from sqlalchemy.engine import Connection

from app.api.schemas.image import AnswerImage
from app.api.schemas.source import Source
from app.config import settings
from app.storage.media import read_image
from app.storage.postgres.media import find_images_for_entity


def images_for_sources(connection: Connection, sources: Sequence[Source]) -> list[AnswerImage]:
    images: dict[str, AnswerImage] = {}
    owners = {}
    for source in sources:
        key = source.table_name, source.entity_id
        if key not in owners:
            owners[key] = find_images_for_entity(connection, *key)
        for row in owners[key]:
            if row['review_status'] != 'approved':
                continue
            image_id = row['image_id']
            if image_id in images:
                if source.id not in images[image_id].source_ids:
                    images[image_id].source_ids.append(source.id)
                continue
            if len(images) == 10:
                continue
            try:
                read_image(settings.media_dir, row)
                image = AnswerImage(
                    image_id=image_id, entity_name=row['entity_name'], media_url=f'/api/media/{image_id}',
                    caption=row['caption'], kind=row['kind'], source_ids=[source.id],
                    source_page_url=row['source_page_url'], credit=row['credit'],
                    width=row['width'], height=row['height'])
            except (OSError, ValueError, RuntimeError):
                # An optional image must not replace or discard a valid text answer.
                continue
            images[image_id] = image
    return list(images.values())
