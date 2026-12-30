from __future__ import annotations

import hashlib
import re

import numpy as np


class FakeEmbedder:
    """Deterministic offline test double; never configured as the production default."""
    def __init__(self, dimension: int = 2048):
        self._dimension = dimension

    @property
    def dimension(self):
        return self._dimension

    def embed_documents(self, texts):
        result = []
        for text in texts:
            vector = np.zeros(self._dimension, dtype=np.float32)
            for token in re.findall(r"[a-z0-9]+", text.lower()):
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                index = int.from_bytes(digest[:4], "little") % self._dimension
                vector[index] += 1.0 if digest[4] % 2 == 0 else -1.0
            norm = np.linalg.norm(vector)
            if norm:
                vector /= norm
            result.append(vector)
        return np.vstack(result).astype(np.float32) if result else np.empty((0, self._dimension), dtype=np.float32)

    def embed_query(self, text):
        return self.embed_documents([text])[0]


class FakeLLM:
    def __init__(self):
        self.last_question = None
        self.last_context = None

    def is_available(self):
        return True

    def answer(self, question, context):
        self.last_question, self.last_context = question, context
        return f"Grounded answer for: {question} [S1]"
