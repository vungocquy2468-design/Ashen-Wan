import hashlib
import json
from math import isfinite
from threading import RLock

from app.config import settings

QUERY_PROMPT = "Instruct: Retrieve Dark Souls III passages that answer the question.\nQuery: "
_model = None
_lock = RLock()


class EmbeddingError(RuntimeError):
    pass


def embedding_config():
    return {
        "model": settings.embedding_model,
        "revision": settings.embedding_revision,
        "dimensions": settings.embedding_dimensions,
        "max_tokens": settings.embedding_max_tokens,
        "query_prompt": QUERY_PROMPT,
        "normalize": True,
    }


def embedding_id():
    return hashlib.sha256(json.dumps(embedding_config(), sort_keys=True).encode()).hexdigest()


def get_model(allow_download=False):
    global _model
    with _lock:
        if _model is None:
            try:
                import torch
                from sentence_transformers import SentenceTransformer

                device = settings.embedding_device
                if device == "auto":
                    device = "cuda" if torch.cuda.is_available() else "cpu"
                if device.startswith("cuda") and not torch.cuda.is_available():
                    raise EmbeddingError("CUDA unavailable; check NVIDIA driver/Docker GPU access or use make index / make backend")
                model = SentenceTransformer(
                    settings.embedding_model,
                    revision=settings.embedding_revision,
                    cache_folder=str(settings.embedding_cache_dir),
                    local_files_only=not allow_download,
                    device=device,
                    model_kwargs={"dtype": torch.float16 if device.startswith("cuda") else torch.float32,
                                  "attn_implementation": "sdpa"},
                )
                model.tokenizer.padding_side = "left"
                model.max_seq_length = settings.embedding_max_tokens
                if model.get_embedding_dimension() != settings.embedding_dimensions:
                    raise ValueError("Embedding dimension does not match configuration")
                _model = model
            except EmbeddingError:
                raise
            except Exception as error:
                if settings.embedding_device.startswith("cuda"):
                    raise EmbeddingError("Cannot load GPU model; check CUDA compatibility and model cache, or use make index / make backend") from error
                raise EmbeddingError("Cannot load embedding model; run the indexing command first") from error
        return _model


def encode(texts, *, query=False, allow_download=False):
    if not texts:
        return []
    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("Embedding input must contain non-empty text")
    prompt = QUERY_PROMPT if query else ""
    # Một model dùng chung; tuần tự hóa inference để tránh nhân đôi VRAM.
    with _lock:
        model = get_model(allow_download)
        lengths = model.tokenizer([prompt + text for text in texts], truncation=False,
                                  padding=False, return_length=True)["length"]
        if max(lengths) > settings.embedding_max_tokens:
            raise ValueError(f"Text exceeds embedding limit of {settings.embedding_max_tokens} tokens")
        try:
            vectors = model.encode(
                texts, prompt=prompt, batch_size=settings.embedding_batch_size,
                normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True,
            ).tolist()
        except Exception as error:
            if settings.embedding_device.startswith("cuda"):
                raise EmbeddingError("GPU inference failed; check CUDA compatibility/free VRAM, or use make index / make backend") from error
            raise EmbeddingError("Embedding inference failed") from error
    if len(vectors) != len(texts) or any(
        len(vector) != settings.embedding_dimensions or not all(map(isfinite, vector))
        for vector in vectors
    ):
        raise EmbeddingError("Model returned invalid vectors")
    return vectors
