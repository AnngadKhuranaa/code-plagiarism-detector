"""All tunable parameters for Doppel.

Every value can be overridden with an environment variable of the same name
prefixed with ``DOPPEL_`` (e.g. ``DOPPEL_WINNOW_K=15``). Detection functions must
receive these as arguments rather than importing this module, so they stay pure.

Only k and w come from SPEC.md. Fusion weights and the flag threshold were fitted by
the benchmark (python -m eval.run_benchmark --update-config; see
eval/reports/benchmark.md). The other detection values and limits are starting points.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]

# Fixed by the database schema: changing it needs a migration.
EMBEDDING_DIM = 768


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

    storage_backend: Literal["local", "azure"] = "local"  # "azure" is not implemented yet

    # --- Auth (SPEC 9) ---
    jwt_secret: SecretStr = SecretStr("")  # required by the API; at least jwt_secret_min_length
    jwt_secret_min_length: int = Field(32, ge=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_ttl_minutes: int = Field(12 * 60, gt=0)
    cookie_name: str = "doppel_session"
    cookie_secure: bool = False  # must be true behind HTTPS
    cookie_samesite: Literal["lax", "strict"] = "lax"
    bcrypt_rounds: int = Field(12, ge=4, le=16)
    password_min_length: int = Field(10, ge=8, le=72)
    max_starter_code_chars: int = Field(200_000, gt=0)

    # --- Upload limits and zip safety (SPEC 7.1, 12) ---
    max_zip_bytes: int = Field(50 * 1024 * 1024, gt=0)
    max_files: int = Field(5000, gt=0)
    max_file_bytes: int = Field(1024 * 1024, gt=0)
    max_uncompressed_bytes: int = Field(200 * 1024 * 1024, gt=0)
    max_compression_ratio: float = Field(100.0, gt=1)
    compression_ratio_min_bytes: int = Field(1024 * 1024, ge=0)  # smaller entries are exempt
    max_path_chars: int = Field(400, gt=0, le=500)  # path columns are VARCHAR(500)
    upload_overhead_bytes: int = Field(64 * 1024, ge=0)  # multipart framing around the zip
    ignored_dir_names: tuple[str, ...] = (
        "__MACOSX",
        "__pycache__",
        "node_modules",
        "venv",
        "site-packages",
    )
    cpp_extensions: tuple[str, ...] = (".cpp", ".cc", ".cxx", ".c++", ".hpp", ".hh", ".hxx", ".h")
    python_extensions: tuple[str, ...] = (".py",)

    # --- Jobs and progress ---
    task_time_limit_seconds: int = Field(30 * 60, gt=0)
    publish_max_retries: int = Field(2, ge=0)
    progress_updates_per_stage: int = Field(20, ge=1)
    sse_poll_seconds: float = Field(1.0, gt=0)
    sse_heartbeat_seconds: float = Field(15.0, gt=0)
    sse_max_seconds: float = Field(10 * 60.0, gt=0)  # client reconnects afterwards

    # --- Parsing (SPEC 7.2) ---
    parse_error_report_limit: int = Field(20, ge=1)  # per file

    # --- Winnowing (SPEC 7.3, 7.4) ---
    winnow_k: int = Field(12, ge=1)
    winnow_w: int = Field(8, ge=1)

    # --- AST profile (SPEC 7.5) ---
    ast_min_subtree_nodes: int = Field(10, ge=1)

    # --- Embeddings (SPEC 7.6) ---
    embed_model_name: str = "microsoft/unixcoder-base"
    # Pinned commit of the model repository; set to the new model's commit (or None
    # for its latest) when changing embed_model_name.
    embed_model_revision: str | None = "5604afdc964f6c53782a6813140ade5216b99006"
    embed_local_files_only: bool = False  # true in production: never contact the Hub
    embed_torch_threads: int = Field(0, ge=0)  # 0 = torch default
    embed_min_chunk_tokens: int = Field(8, ge=1)
    embed_canonical_names: bool = True  # rename student-chosen identifiers to v1, v2, ...
    embed_dim: int = Field(EMBEDDING_DIM, ge=EMBEDDING_DIM, le=EMBEDDING_DIM)
    embed_chunk_tokens: int = Field(512, gt=0, le=1024)
    embed_chunk_overlap_tokens: int = Field(64, ge=0)
    embed_batch_size: int = Field(8, gt=0)

    # --- Candidate generation (SPEC 7.7) ---
    candidate_min_shared_fingerprints: int = Field(5, ge=1)  # M
    candidate_top_k_neighbours: int = Field(10, ge=1)  # K
    ann_ef_search: int = Field(100, ge=1)  # HNSW search breadth; raised to K if lower

    # --- Scoring and fusion (SPEC 7.8) ---
    fusion_method: Literal["weighted_max", "logistic"] = "logistic"
    fusion_weight_winnow: float = 6.5137
    fusion_weight_ast: float = 6.4613
    fusion_weight_embed: float = 0.0
    fusion_bias: float = -3.5441  # used by "logistic" only
    flag_threshold: float = Field(0.5684, ge=0, le=1)

    # --- Matched regions (SPEC 7.9) ---
    region_merge_gap_lines: int = Field(1, ge=0)

    # --- Clusters (SPEC 7.11) ---
    cluster_louvain_min_size: int = Field(20, ge=2)
    cluster_louvain_resolution: float = Field(1.0, gt=0)
    cluster_louvain_seed: int = 42

    # --- Results API (SPEC 9) ---
    pairs_page_size: int = Field(50, ge=1)
    pairs_max_page_size: int = Field(200, ge=1)
    stats_histogram_bins: int = Field(20, ge=1, le=100)
    max_review_note_chars: int = Field(5000, ge=1)
    csv_stream_chunk_rows: int = Field(500, ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
