from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from sqlalchemy.engine import Connection

from app.api.dependencies import get_connection
from app.config import settings
from app.services.media_service import get_media

router = APIRouter(prefix='/media', tags=['media'])


@router.get('/{image_id}', response_class=Response, responses={
    200: {'description': 'Reviewed raster image', 'content': {'image/jpeg': {}, 'image/png': {}, 'image/webp': {}}},
    304: {'description': 'Unchanged approved image'},
    404: {'description': 'Image not found'},
})
def image(
    request: Request,
    image_id: str = Path(..., pattern=r'^[0-9a-f]{64}$'),
    connection: Connection = Depends(get_connection),
) -> Response:
    result = get_media(connection, image_id, settings.media_dir)
    if result is None:
        raise HTTPException(404, detail='Image not found', headers={'Cache-Control': 'no-store'})
    row, payload = result
    etag = f'"{row["content_hash"]}"'
    headers = {'ETag': etag, 'Cache-Control': 'private, max-age=600, must-revalidate',
               'X-Content-Type-Options': 'nosniff', 'Content-Disposition': 'inline'}
    validators = [value.strip().removeprefix('W/') for value in request.headers.get('if-none-match', '').split(',')]
    if '*' in validators or etag in validators:
        return Response(status_code=304, headers=headers)
    return Response(payload, media_type=row['mime_type'], headers=headers)
