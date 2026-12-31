from __future__ import annotations

import pytest

from embedding.embedder import SentenceTransformerEmbedder


def test_embedder_rejects_loaded_model_without_dimension() -> None:
    embedder = SentenceTransformerEmbedder("test/model")
    embedder._model = object()

    with pytest.raises(RuntimeError, match="output dimension"):
        _ = embedder.dimension


def test_embedder_rejects_loaded_model_without_device() -> None:
    embedder = SentenceTransformerEmbedder("test/model")
    embedder._model = object()
    embedder._dimension = 384

    with pytest.raises(RuntimeError, match="execution device"):
        _ = embedder.device
