from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path
from threading import RLock

import numpy as np

logger = logging.getLogger(__name__)


class PersistentVectorStore:
    """Cosine similarity index using FAISS when installed, with a durable NumPy fallback.

    Embeddings are normalized before insertion, so inner product equals cosine similarity.
    The application requirements install faiss-cpu; the NumPy implementation keeps offline
    tests and minimal development environments functional without pretending FAISS is present.
    """

    def __init__(self, index_path: Path, dimension: int):
        self.index_path = Path(index_path)
        self.dimension = dimension
        self._lock = RLock()
        self.backend = "numpy"
        self.recovered_corrupt_index = False
        self._faiss = None
        self._index = None
        self._ids = np.empty((0,), dtype=np.int64)
        self._vectors = np.empty((0, dimension), dtype=np.float32)
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            import faiss
            self._faiss = faiss
            self.backend = "faiss"
            self._index = faiss.IndexIDMap2(faiss.IndexFlatIP(dimension))
            if self.index_path.exists():
                loaded = faiss.read_index(str(self.index_path))
                if loaded.d != dimension:
                    raise ValueError(
                        f"Existing FAISS dimension {loaded.d} does not match configured {dimension}. "
                        "Use the original embedding model or rebuild the index."
                    )
                self._index = loaded
        except ImportError:
            self._load_numpy()
        except Exception:
            logger.exception("FAISS index could not be loaded; creating a fresh index for SQLite-backed rebuild.")
            self._index = self._faiss.IndexIDMap2(self._faiss.IndexFlatIP(dimension))
            self.recovered_corrupt_index = True

    @property
    def ntotal(self) -> int:
        with self._lock:
            if self.backend == "faiss":
                return int(self._index.ntotal)
            return int(self._ids.size)

    def add(self, vectors: np.ndarray, vector_ids: Iterable[int]) -> None:
        ids = np.asarray(list(vector_ids), dtype=np.int64)
        vectors = self._prepare(vectors)
        if vectors.shape[0] != ids.shape[0]:
            raise ValueError("Number of vectors must equal number of vector IDs")
        if ids.size == 0:
            return
        with self._lock:
            self.remove(ids)
            if self.backend == "faiss":
                self._index.add_with_ids(vectors, ids)
            else:
                self._ids = np.concatenate([self._ids, ids])
                self._vectors = np.concatenate([self._vectors, vectors], axis=0)
            self.save()

    def remove(self, vector_ids: Iterable[int]) -> None:
        ids = np.asarray(list(vector_ids), dtype=np.int64)
        if ids.size == 0:
            return
        with self._lock:
            if self.backend == "faiss":
                selector = self._faiss.IDSelectorBatch(ids.size, self._faiss.swig_ptr(ids))
                self._index.remove_ids(selector)
            else:
                keep = ~np.isin(self._ids, ids)
                self._ids = self._ids[keep]
                self._vectors = self._vectors[keep]
            self.save()

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[int, float]]:
        if top_k <= 0 or self.ntotal == 0:
            return []
        query = self._prepare(np.asarray(query_vector, dtype=np.float32).reshape(1, -1))
        with self._lock:
            if self.backend == "faiss":
                scores, ids = self._index.search(query, min(top_k, self.ntotal))
                return [
                    (int(vector_id), float(score))
                    for vector_id, score in zip(ids[0], scores[0]) if vector_id >= 0
                ]
            scores = self._vectors @ query[0]
            take = np.argsort(scores)[::-1][:top_k]
            return [(int(self._ids[i]), float(scores[i])) for i in take]

    def rebuild(self, vectors: np.ndarray, vector_ids: Iterable[int]) -> None:
        ids = np.asarray(list(vector_ids), dtype=np.int64)
        vectors = self._prepare(vectors)
        if vectors.shape[0] != ids.shape[0]:
            raise ValueError("Number of vectors must equal number of vector IDs")
        with self._lock:
            if self.backend == "faiss":
                self._index = self._faiss.IndexIDMap2(self._faiss.IndexFlatIP(self.dimension))
                if ids.size:
                    self._index.add_with_ids(vectors, ids)
            else:
                self._ids = ids.copy()
                self._vectors = vectors.copy()
            self.save()

    def save(self) -> None:
        with self._lock:
            if self.backend == "faiss":
                self._faiss.write_index(self._index, str(self.index_path))
            else:
                with self.index_path.with_suffix(self.index_path.suffix + ".npz").open("wb") as handle:
                    np.savez_compressed(handle, ids=self._ids, vectors=self._vectors, dimension=self.dimension)

    def _load_numpy(self) -> None:
        fallback = self.index_path.with_suffix(self.index_path.suffix + ".npz")
        if fallback.exists():
            with np.load(fallback, allow_pickle=False) as stored:
                stored_dimension = int(stored["dimension"])
                if stored_dimension != self.dimension:
                    raise ValueError(
                        f"Existing vector dimension {stored_dimension} does not match configured {self.dimension}."
                    )
                self._ids = np.asarray(stored["ids"], dtype=np.int64)
                self._vectors = np.asarray(stored["vectors"], dtype=np.float32)

    def _prepare(self, vectors: np.ndarray) -> np.ndarray:
        array = np.asarray(vectors, dtype=np.float32)
        if array.ndim != 2 or array.shape[1] != self.dimension:
            raise ValueError(f"Expected vectors of shape (n, {self.dimension}), got {array.shape}")
        if not np.isfinite(array).all():
            raise ValueError("Vectors contain non-finite values")
        norms = np.linalg.norm(array, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return np.ascontiguousarray(array / norms, dtype=np.float32)
