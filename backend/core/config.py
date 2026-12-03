"""All tunable parameters for Doppel.

Every value can be overridden with an environment variable of the same name
prefixed with ``DOPPEL_`` (e.g. ``DOPPEL_WINNOW_K=15``). Detection functions must
receive these as arguments rather than importing this module, so they stay pure.

Only k and w come from SPEC.md. The other detection values and limits are
starting points; fusion weights and the threshold are to be set by the benchmark.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DOPPEL_",
        env_file=REPO_ROOT / ".env",
        extra="ignore",
    )

    # --- Infrastructure ---
    database_url: str = "postgresql+psycopg://doppel:doppel@127.0.0.1:5440/doppel"
    redis_url: str = "redis://127.0.0.1:6390/0"
    upload_dir: Path = REPO_ROOT / "backend" / "var" / "uploads"

    # --- Upload limits and zip safety (SPEC 7.1, 12) ---
    max_zip_bytes: int = Field(50 * 1024 * 1024, gt=0)
    max_files: int = Field(5000, gt=0)
    max_file_bytes: int = Field(1024 * 1024, gt=0)
    max_uncompressed_bytes: int = Field(200 * 1024 * 1024, gt=0)
    max_compression_ratio: float = Field(100.0, gt=1)
    cpp_extensions: tuple[str, ...] = (".cpp", ".cc", ".cxx", ".c++", ".hpp", ".hh", ".hxx", ".h")
    python_extensions: tuple[str, ...] = (".py",)

    # --- Winnowing (SPEC 7.3, 7.4) ---
    winnow_k: int = Field(12, ge=1)
    winnow_w: int = Field(8, ge=1)

    # --- AST profile (SPEC 7.5) ---
    ast_min_subtree_nodes: int = Field(10, ge=1)

    # --- Embeddings (SPEC 7.6) ---
    embed_model_name: str = "microsoft/unixcoder-base"
    embed_dim: int = Field(768, gt=0)
    embed_chunk_tokens: int = Field(512, gt=0, le=1024)
    embed_chunk_overlap_tokens: int = Field(64, ge=0)
    embed_batch_size: int = Field(8, gt=0)
    embed_per_function: bool = False

    # --- Candidate generation (SPEC 7.7) ---
    candidate_min_shared_fingerprints: int = Field(5, ge=1)  # M
    candidate_top_k_neighbours: int = Field(10, ge=1)  # K

    # --- Scoring and fusion (SPEC 7.8) ---
    fusion_method: Literal["weighted_max", "logistic"] = "weighted_max"
    fusion_weight_winnow: float = 1.0
    fusion_weight_ast: float = 0.9
    fusion_weight_embed: float = 0.8
    fusion_bias: float = 0.0  # used by "logistic" only
    flag_threshold: float = Field(0.75, ge=0, le=1)

    # --- Matched regions (SPEC 7.9) ---
    region_merge_gap_lines: int = Field(1, ge=0)

    # --- Clusters (SPEC 7.11) ---
    cluster_louvain_min_size: int = Field(20, ge=2)
    cluster_louvain_resolution: float = Field(1.0, gt=0)
    cluster_louvain_seed: int = 42


@lru_cache
def get_settings() -> Settings:
    return Settings()
