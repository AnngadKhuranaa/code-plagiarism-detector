"""Test doubles."""

import hashlib
from collections.abc import Sequence

import numpy as np

from core.config import EMBEDDING_DIM
from detection.embeddings import EmbeddedText


class FakeEmbedder:
    """Deterministic bag-of-words vectors: texts with the same words point the same way."""

    def __init__(self) -> None:
        self.calls: list[int] = []  # number of texts per call

    @property
    def dim(self) -> int:
        return EMBEDDING_DIM

    def embed(self, texts: Sequence[str]) -> list[EmbeddedText]:
        self.calls.append(len(texts))
        results = []
        for text in texts:
            vector = np.zeros(EMBEDDING_DIM)
            words = text.split()
            for word in words:
                digest = hashlib.blake2b(word.encode(), digest_size=4).digest()
                vector[int.from_bytes(digest, "big") % EMBEDDING_DIM] += 1.0
            results.append(EmbeddedText(vector, float(len(words))))
        return results
