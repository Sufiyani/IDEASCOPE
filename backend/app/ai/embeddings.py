"""Text embeddings: turn text into 1024 numbers that describe its meaning.

Similar meanings give similar vectors, so cosine similarity between two
vectors tells how close two texts are. BGE-M3 runs on the CPU and understands
English and Roman Urdu.

Two embedders exist:
- BgeM3Embedder: the real model (about 2 GB download on first use, then cached).
- MockEmbedder: fake but stable vectors, for weak laptops and fast tests.
Pick one with the environment variable EMBEDDING_PROVIDER = "real" | "mock".
"""

from __future__ import annotations

import hashlib
import os
import threading
from functools import lru_cache

import numpy as np

EMBEDDING_DIM = 1024
DEFAULT_MODEL = "BAAI/bge-m3"


class Embedder:
    """Common interface: list of texts in, matrix of unit-length vectors out."""

    dim: int = EMBEDDING_DIM

    def encode(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode([text])[0]


class BgeM3Embedder(Embedder):
    def __init__(self, model_name: str = DEFAULT_MODEL, batch_size: int = 16):
        self.model_name = model_name
        self.batch_size = batch_size
        self._model = None  # loaded on first use, because loading takes several seconds
        # the worker runs several jobs in threads: one model in memory, one encode at a time
        # (an encode already uses every CPU core; the long waits are the Claude calls)
        self._lock = threading.Lock()

    def _cached(self) -> bool:
        """True when the model files are already in the local Hugging Face cache."""
        hub = os.getenv("HF_HUB_CACHE") or os.path.join(
            os.getenv("HF_HOME", os.path.join(os.path.expanduser("~"), ".cache", "huggingface")),
            "hub",
        )
        snapshots = os.path.join(hub, "models--" + self.model_name.replace("/", "--"), "snapshots")
        return os.path.isdir(snapshots) and bool(os.listdir(snapshots))

    def _load(self):
        if self._model is None:
            if self._cached():
                # no online checks at all (transformers otherwise asks Hugging Face in the
                # background about a newer file format); must be set before the import
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
            from sentence_transformers import SentenceTransformer

            try:
                # the model is already in the local cache on a running server: load it from
                # disk without asking Hugging Face online (faster, and works if HF is down)
                self._model = SentenceTransformer(
                    self.model_name, device="cpu", local_files_only=True
                )
            except Exception:  # noqa: BLE001 - not cached yet (fresh server): download once
                self._model = SentenceTransformer(self.model_name, device="cpu")
        return self._model

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def encode(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            vectors = self._load().encode(
                texts,
                batch_size=self.batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return np.asarray(vectors, dtype=np.float32)


class MockEmbedder(Embedder):
    """Same text always gives the same vector; different texts are unrelated."""

    def encode(self, texts: list[str]) -> np.ndarray:
        rows = []
        for text in texts:
            seed = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")
            vector = np.random.default_rng(seed).standard_normal(self.dim)
            rows.append(vector / np.linalg.norm(vector))
        return np.asarray(rows, dtype=np.float32)


_EMBEDDER_LOCK = threading.Lock()


def get_embedder() -> Embedder:
    """The embedder chosen in the environment; created once per process (thread-safe)."""
    with _EMBEDDER_LOCK:
        return _make_embedder()


@lru_cache(maxsize=1)
def _make_embedder() -> Embedder:
    provider = os.getenv("EMBEDDING_PROVIDER", "real").lower()
    if provider == "mock":
        return MockEmbedder()
    return BgeM3Embedder(os.getenv("EMBEDDING_MODEL", DEFAULT_MODEL))
