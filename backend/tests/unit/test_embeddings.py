from unittest.mock import Mock

import numpy as np
import pytest

from app.config import settings
from app.rag import embeddings


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setattr(settings, "embedding_dimensions", 3)
    value = Mock()
    value.tokenizer.side_effect = lambda texts, **kwargs: {"length": [len(text) for text in texts]}
    value.encode.return_value = np.array([[1.0, 0.0, 0.0]])
    monkeypatch.setattr(embeddings, "get_model", lambda *args: value)
    return value


def test_query_instruction_and_document_encoding_are_distinct(model):
    assert embeddings.encode(["Fire Keeper"]) == [[1.0, 0.0, 0.0]]
    assert model.encode.call_args.kwargs["prompt"] == ""
    embeddings.encode(["Who is Fire Keeper?"], query=True)
    assert model.encode.call_args.kwargs["prompt"] == embeddings.QUERY_PROMPT
    assert model.encode.call_args.kwargs["normalize_embeddings"] is True


@pytest.mark.parametrize("text", ["", "   "])
def test_empty_input_is_rejected(model, text):
    with pytest.raises(ValueError, match="non-empty"):
        embeddings.encode([text])
    model.encode.assert_not_called()


def test_overlong_input_is_not_silently_truncated(model, monkeypatch):
    monkeypatch.setattr(settings, "embedding_max_tokens", 128)
    with pytest.raises(ValueError, match="limit"):
        embeddings.encode(["x" * 129])
    model.encode.assert_not_called()


@pytest.mark.parametrize("vector", [[[float("nan"), 0, 0]], [[1, 0]], []])
def test_invalid_model_output_is_rejected(model, vector):
    model.encode.return_value = np.array(vector)
    with pytest.raises(embeddings.EmbeddingError, match="invalid vectors"):
        embeddings.encode(["text"])


def test_embedding_identity_changes_with_revision_and_query_prompt(monkeypatch):
    before = embeddings.embedding_id()
    monkeypatch.setattr(settings, "embedding_revision", "another-revision")
    assert embeddings.embedding_id() != before


def test_embedding_identity_is_shared_by_cpu_and_gpu(monkeypatch):
    monkeypatch.setattr(settings, "embedding_device", "cpu")
    before = embeddings.embedding_id()
    monkeypatch.setattr(settings, "embedding_device", "cuda")
    assert embeddings.embedding_id() == before


def test_explicit_gpu_without_cuda_reports_cpu_command(monkeypatch):
    import torch

    monkeypatch.setattr(embeddings, "_model", None)
    monkeypatch.setattr(settings, "embedding_device", "cuda")
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    with pytest.raises(embeddings.EmbeddingError, match="make index.*make backend"):
        embeddings.get_model()

