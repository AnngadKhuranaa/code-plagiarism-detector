"""The worker's embedding model, loaded once per process and reused for every batch.

Run ``python -m jobs.embedder`` once to download the configured model into the
Hugging Face cache; after that, DOPPEL_EMBED_LOCAL_FILES_ONLY=true keeps workers
offline.
"""

from functools import lru_cache

from core.config import Settings, get_settings
from detection.embeddings import Embedder
from detection.unixcoder import UnixcoderEmbedder


@lru_cache(maxsize=1)
def _load(
    model_name: str,
    revision: str | None,
    window_tokens: int,
    overlap_tokens: int,
    batch_size: int,
    threads: int,
    local_files_only: bool,
) -> UnixcoderEmbedder:
    return UnixcoderEmbedder(
        model_name, revision, window_tokens, overlap_tokens, batch_size, threads, local_files_only
    )


def get_embedder(settings: Settings) -> Embedder:
    """The cached model; a settings change (in tests) loads the new one instead."""
    return _load(
        settings.embed_model_name,
        settings.embed_model_revision,
        settings.embed_chunk_tokens,
        settings.embed_chunk_overlap_tokens,
        settings.embed_batch_size,
        settings.embed_torch_threads,
        settings.embed_local_files_only,
    )


if __name__ == "__main__":
    settings = get_settings()
    embedder = get_embedder(settings)
    print(f"{settings.embed_model_name} ready ({embedder.dim} dimensions)")
