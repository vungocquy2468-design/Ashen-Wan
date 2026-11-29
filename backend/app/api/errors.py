import httpx
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from app.rag.embeddings import EmbeddingError
from app.storage.qdrant.collections import VectorStoreError

# Lỗi hạ tầng tra cứu (model embedding, Qdrant, mạng): trả 503, không lộ chi tiết nội bộ.
RETRIEVAL_ERRORS: tuple[type[Exception], ...] = (
    EmbeddingError, VectorStoreError, httpx.HTTPError, ResponseHandlingException, UnexpectedResponse,
)
