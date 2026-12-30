from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    @property
    def dimension(self) -> int: ...
    def embed_documents(self, texts: Sequence[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    """Lazy-loaded, local SentenceTransformers embedding provider."""

    def __init__(self, model_name: str, device: str = "auto", batch_size: int = 32):
        self.model_name = model_name
        self.requested_device = device
        self.batch_size = batch_size
        self._model = None
        self._dimension: int | None = None
        self._device: str | None = None

    def _load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "SentenceTransformers is not installed. Install requirements.txt and restart."
            ) from exc

        device = self.requested_device
        if device == "auto":
            if torch.cuda.is_available():
                device = "cuda"
            elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
                device = "mps"
            else:
                device = "cpu"
        self._model = SentenceTransformer(self.model_name, device=device)
        # Keep compatibility with older SentenceTransformers releases while using the
        # non-deprecated API where it is available.
        dimension_getter = getattr(self._model, "get_embedding_dimension", None)
        if dimension_getter is None:
            dimension_getter = self._model.get_sentence_embedding_dimension
        self._dimension = int(dimension_getter())
        self._device = device

    @property
    def dimension(self) -> int:
        self._load()
        if self._dimension is None:
            raise RuntimeError("Embedding model loaded without reporting its output dimension.")
        return self._dimension

    @property
    def device(self) -> str:
        self._load()
        if self._device is None:
            raise RuntimeError("Embedding model loaded without reporting its execution device.")
        return self._device

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)
        self._load()
        vectors = self._model.encode(
            list(texts), batch_size=self.batch_size, convert_to_numpy=True,
            normalize_embeddings=True, show_progress_bar=False,
        )
        array = np.asarray(vectors, dtype=np.float32)
        if array.ndim != 2 or array.shape[1] != self.dimension:
            raise RuntimeError(f"Embedding dimension mismatch: expected {self.dimension}, received {array.shape}")
        if not np.isfinite(array).all():
            raise RuntimeError("Embedding model returned NaN or infinite values.")
        return array

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([text])[0]
