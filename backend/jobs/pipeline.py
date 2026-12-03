"""Batch pipeline (SPEC 7): Extract, Parse (+ AST), Fingerprint, Embed and Compare so far.

Every stage replaces its own output, so the whole run is idempotent: a redelivered
task simply rebuilds the batch from the stored upload.
"""

import logging
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

import numpy as np
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from core.config import EMBEDDING_DIM, Settings, get_settings
from core.db import get_engine
from core.models import (
    Assignment,
    AstProfile,
    Batch,
    BatchStatus,
    Cluster,
    Fingerprint,
    Language,
    PairResult,
    Submission,
    SubmissionEmbedding,
    SubmissionFile,
)
from core.storage import get_storage
from detection.ast_profile import SubtreeProfile, build_profile, matched_subtrees
from detection.candidates import union_candidates
from detection.embeddings import Embedder, Vector, chunk_source, embed_score, embed_submission
from detection.extract import ArchiveRejected, ExtractLimits, ExtractResult, extract_submissions
from detection.normalize import SourceLanguage, normalize, normalize_tree, parse_source
from detection.scoring import ast_score, winnow_score
from detection.starter import (
    exclude_starter,
    starter_chunk_texts,
    starter_hashes,
    starter_subtree_hashes,
)
from detection.winnow import winnow
from jobs.candidates import fingerprint_candidates, neighbour_candidates
from jobs.embedder import get_embedder

logger = logging.getLogger(__name__)

# Share of the progress bar each stage covers. Embedding gets the widest slice
# because model inference dominates the run time.
STAGE_PROGRESS: dict[BatchStatus, tuple[int, int]] = {
    BatchStatus.EXTRACTING: (0, 10),
    BatchStatus.PARSING: (10, 20),
    BatchStatus.FINGERPRINTING: (20, 35),
    BatchStatus.EMBEDDING: (35, 75),
    BatchStatus.COMPARING: (75, 90),
    BatchStatus.CLUSTERING: (90, 100),
}


class _BatchGone(Exception):
    """The batch row was deleted while the pipeline was running."""


def extract_limits(settings: Settings) -> ExtractLimits:
    return ExtractLimits(
        max_zip_bytes=settings.max_zip_bytes,
        max_files=settings.max_files,
        max_file_bytes=settings.max_file_bytes,
        max_uncompressed_bytes=settings.max_uncompressed_bytes,
        max_compression_ratio=settings.max_compression_ratio,
        compression_ratio_min_bytes=settings.compression_ratio_min_bytes,
        max_path_chars=settings.max_path_chars,
        ignored_dir_names=settings.ignored_dir_names,
    )


def source_extensions(language: Language, settings: Settings) -> tuple[str, ...]:
    if language is Language.CPP:
        return settings.cpp_extensions
    if language is Language.PYTHON:
        return settings.python_extensions
    raise ArchiveRejected(f"{language.value} is not supported yet")


def _lock_batch(session: Session, batch_id: int) -> Batch | None:
    """Row lock, so two deliveries of the same task cannot interleave their writes."""
    return session.scalar(select(Batch).where(Batch.id == batch_id).with_for_update())


def _report(
    session: Session, batch_id: int, status: BatchStatus, message: str, done: float = 0.0
) -> Batch:
    """Record the stage and how far through it we are (0..1), and publish it."""
    batch = _lock_batch(session, batch_id)
    if batch is None:
        raise _BatchGone
    low, high = STAGE_PROGRESS[status]
    batch.status = status
    batch.progress = low + round((high - low) * min(max(done, 0.0), 1.0))
    batch.stage_message = message
    session.commit()
    return batch


def _progress_every(total: int, settings: Settings) -> int:
    return max(1, total // settings.progress_updates_per_stage)


def _clear_results(session: Session, batch_id: int) -> None:
    session.execute(delete(PairResult).where(PairResult.batch_id == batch_id))
    session.execute(delete(Cluster).where(Cluster.batch_id == batch_id))
    # Files, fingerprints, embeddings and AST profiles go with their submission.
    session.execute(delete(Submission).where(Submission.batch_id == batch_id))


def _fail(
    session: Session, batch_id: int, error: str, skipped: list[dict[str, str]] | None = None
) -> None:
    session.rollback()
    batch = _lock_batch(session, batch_id)
    if batch is None:
        return
    _clear_results(session, batch_id)
    batch.status = BatchStatus.FAILED
    batch.error = error
    if skipped is not None:
        batch.skipped_files = skipped
    batch.stage_message = "Processing failed"
    batch.finished_at = datetime.now(UTC)
    session.commit()


def _submission_ids(session: Session, batch_id: int) -> Sequence[int]:
    query = select(Submission.id).where(Submission.batch_id == batch_id).order_by(Submission.id)
    return session.scalars(query).all()


def _files(session: Session, submission_id: int) -> Sequence[SubmissionFile]:
    query = (
        select(SubmissionFile)
        .where(SubmissionFile.submission_id == submission_id)
        .order_by(SubmissionFile.path)
    )
    return session.scalars(query).all()


def _extract_stage(session: Session, batch_id: int, settings: Settings) -> bool:
    """Stage 1. Returns False if the batch failed and the pipeline should stop."""
    batch = _report(session, batch_id, BatchStatus.EXTRACTING, "Extracting archive")
    batch.error = None
    batch.finished_at = None
    batch.skipped_files = []
    assignment = session.get_one(Assignment, batch.assignment_id)
    language, upload_path = assignment.language, batch.upload_path
    session.commit()

    with get_storage().local_path(upload_path) as path:
        result: ExtractResult = extract_submissions(
            path, source_extensions(language, settings), extract_limits(settings)
        )

    locked = _lock_batch(session, batch_id)
    if locked is None:
        raise _BatchGone
    skipped = [asdict(s) for s in result.skipped]
    if not result.submissions:
        _fail(session, batch_id, f"No {language.value} source files found in the archive", skipped)
        return False

    _clear_results(session, batch_id)
    session.add_all(
        Submission(
            batch_id=batch_id,
            student_key=found.student_key,
            file_count=len(found.files),
            loc=found.loc,
            content_hash=found.content_hash,
            files=[
                SubmissionFile(path=f.path, content=f.content, lang=language) for f in found.files
            ],
        )
        for found in result.submissions
    )
    locked.skipped_files = skipped
    session.commit()
    _report(
        session,
        batch_id,
        BatchStatus.EXTRACTING,
        f"Extracted {len(result.submissions)} submissions, skipped {len(skipped)} files",
        1.0,
    )
    return True


def _parse_stage(
    session: Session,
    batch_id: int,
    language: SourceLanguage,
    starter_code: str | None,
    settings: Settings,
) -> None:
    """Stages 2 and 5: record parse errors and build each submission's AST profile.

    Both come from the same parse. Token streams are not kept: holding a whole
    batch's tokens would cost far more memory than re-tokenising each submission in
    the next stage, which takes milliseconds with tree-sitter.
    """
    min_nodes = settings.ast_min_subtree_nodes
    excluded = starter_subtree_hashes(starter_code, language, min_nodes)
    ids = _submission_ids(session, batch_id)
    every = _progress_every(len(ids), settings)
    _report(session, batch_id, BatchStatus.PARSING, f"Parsing {len(ids)} submissions")
    session.execute(delete(AstProfile).where(AstProfile.submission_id.in_(ids)))
    failed = 0
    for done, submission_id in enumerate(ids, start=1):
        errors: list[str] = []
        trees = []
        for file in _files(session, submission_id):
            tree = parse_source(file.content, language)
            parsed = normalize_tree(tree, language, settings.parse_error_report_limit)
            errors.extend(f"{file.path}: {message}" for message in parsed.parse_errors)
            trees.append((file.path, tree))
        counts, locations = build_profile(trees, language, min_nodes, excluded).to_json()
        session.add(
            AstProfile(
                submission_id=submission_id, subtree_hashes=counts, subtree_locations=locations
            )
        )
        submission = session.get_one(Submission, submission_id)
        submission.parse_ok = not errors
        submission.parse_errors = "\n".join(errors) or None
        failed += bool(errors)
        if done % every == 0:
            session.commit()
            _report(session, batch_id, BatchStatus.PARSING, "Parsing submissions", done / len(ids))
    session.commit()
    _report(
        session,
        batch_id,
        BatchStatus.PARSING,
        f"Parsed {len(ids)} submissions and built AST profiles; "
        f"{failed} with syntax errors (analysed anyway)",
        1.0,
    )


def _fingerprint_stage(
    session: Session,
    batch_id: int,
    language: SourceLanguage,
    starter_code: str | None,
    settings: Settings,
) -> None:
    """Stages 3 and 4: winnow every file and drop fingerprints from the starter code."""
    k, w = settings.winnow_k, settings.winnow_w
    excluded = starter_hashes(starter_code, language, k)
    ids = _submission_ids(session, batch_id)
    every = _progress_every(len(ids), settings)
    _report(session, batch_id, BatchStatus.FINGERPRINTING, "Fingerprinting submissions")
    session.execute(delete(Fingerprint).where(Fingerprint.batch_id == batch_id))
    total = 0
    for done, submission_id in enumerate(ids, start=1):
        rows = [
            {
                "batch_id": batch_id,
                "submission_id": submission_id,
                "file_id": file.id,
                "hash": fp.hash,
                "start_line": fp.start_line,
                "end_line": fp.end_line,
            }
            for file in _files(session, submission_id)
            for fp in exclude_starter(
                winnow(normalize(file.content, language).tokens, k, w), excluded
            )
        ]
        if rows:
            session.execute(insert(Fingerprint), rows)
            total += len(rows)
        if done % every == 0:
            session.commit()
            _report(
                session,
                batch_id,
                BatchStatus.FINGERPRINTING,
                "Fingerprinting submissions",
                done / len(ids),
            )
    session.commit()
    note = " after removing starter code" if excluded else ""
    _report(
        session,
        batch_id,
        BatchStatus.FINGERPRINTING,
        f"Stored {total} fingerprints{note}",
        1.0,
    )


def _ast_regions(a: SubtreeProfile, b: SubtreeProfile) -> list[dict[str, Any]]:
    return [
        {
            "file_a": m.file_a,
            "lines_a": list(m.lines_a),
            "file_b": m.file_b,
            "lines_b": list(m.lines_b),
            "detector": "ast",
        }
        for m in matched_subtrees(a, b)
    ]


def _load_profiles(session: Session, batch_id: int) -> dict[int, SubtreeProfile]:
    query = (
        select(AstProfile.submission_id, AstProfile.subtree_locations)
        .join(Submission, Submission.id == AstProfile.submission_id)
        .where(Submission.batch_id == batch_id)
    )
    return {sid: SubtreeProfile.from_json(locations) for sid, locations in session.execute(query)}


def _embed_stage(
    session: Session,
    batch_id: int,
    language: SourceLanguage,
    starter_code: str | None,
    settings: Settings,
    embedder: Embedder | None,
) -> None:
    """Stage 6: one pooled UniXcoder vector per submission, stored in pgvector."""
    ids = _submission_ids(session, batch_id)
    every = _progress_every(len(ids), settings)
    _report(session, batch_id, BatchStatus.EMBEDDING, "Loading the embedding model")
    model = embedder or get_embedder(settings)  # cached: loads once per worker process
    if model.dim != EMBEDDING_DIM:
        raise RuntimeError(
            f"Embedding model has {model.dim} dimensions, schema has {EMBEDDING_DIM}"
        )
    min_tokens = settings.embed_min_chunk_tokens
    canonical = settings.embed_canonical_names
    excluded = starter_chunk_texts(starter_code, language, min_tokens, canonical)
    _report(session, batch_id, BatchStatus.EMBEDDING, f"Embedding {len(ids)} submissions")
    session.execute(delete(SubmissionEmbedding).where(SubmissionEmbedding.batch_id == batch_id))
    stored = 0
    for done, submission_id in enumerate(ids, start=1):
        chunks = [
            chunk
            for file in _files(session, submission_id)
            for chunk in chunk_source(
                parse_source(file.content, language), file.content, language, min_tokens, canonical
            )
            if chunk.text not in excluded
        ]
        vector = embed_submission(chunks, model)
        if vector is not None:
            session.add(
                SubmissionEmbedding(
                    submission_id=submission_id, batch_id=batch_id, vector=vector.astype(np.float32)
                )
            )
            stored += 1
        if done % every == 0:
            session.commit()
            _report(
                session, batch_id, BatchStatus.EMBEDDING, "Embedding submissions", done / len(ids)
            )
    session.commit()
    _report(session, batch_id, BatchStatus.EMBEDDING, f"Embedded {stored} submissions", 1.0)


def _hash_sets(session: Session, batch_id: int, ids: set[int]) -> dict[int, set[int]]:
    query = (
        select(Fingerprint.submission_id, Fingerprint.hash)
        .distinct()
        .where(Fingerprint.batch_id == batch_id, Fingerprint.submission_id.in_(ids))
    )
    hashes: dict[int, set[int]] = {i: set() for i in ids}
    for submission_id, value in session.execute(query):
        hashes[submission_id].add(value)
    return hashes


def _load_vectors(session: Session, batch_id: int) -> dict[int, Vector]:
    query = select(SubmissionEmbedding.submission_id, SubmissionEmbedding.vector).where(
        SubmissionEmbedding.batch_id == batch_id
    )
    return {sid: np.asarray(vector, dtype=np.float64) for sid, vector in session.execute(query)}


def _compare_stage(session: Session, batch_id: int, settings: Settings) -> None:
    """Stages 7 and 8 so far: candidate pairs from both generators, and three scores."""
    _report(session, batch_id, BatchStatus.COMPARING, "Finding candidate pairs")
    by_fingerprints = {
        (p.sub_a, p.sub_b): p
        for p in fingerprint_candidates(
            session, batch_id, settings.candidate_min_shared_fingerprints
        )
    }
    by_neighbours = neighbour_candidates(
        session, batch_id, settings.candidate_top_k_neighbours, settings.ann_ef_search
    )
    candidates = union_candidates(by_fingerprints, by_neighbours)

    # Pairs found only by embeddings share fewer than M fingerprints; count them here.
    needed = {s for pair in candidates if pair not in by_fingerprints for s in pair}
    hashes = _hash_sets(session, batch_id, needed)
    profiles = _load_profiles(session, batch_id)
    vectors = _load_vectors(session, batch_id)
    empty = SubtreeProfile()

    def winnow(pair: tuple[int, int]) -> float:
        if found := by_fingerprints.get(pair):
            return winnow_score(found.shared, found.fingerprints_a, found.fingerprints_b)
        a, b = hashes[pair[0]], hashes[pair[1]]
        return winnow_score(len(a & b), len(a), len(b))

    def embedding(pair: tuple[int, int]) -> float | None:
        a, b = vectors.get(pair[0]), vectors.get(pair[1])
        return None if a is None or b is None else embed_score(a, b)

    session.execute(delete(PairResult).where(PairResult.batch_id == batch_id))
    if candidates:
        session.execute(
            insert(PairResult),
            [
                {
                    "batch_id": batch_id,
                    "sub_a": a,
                    "sub_b": b,
                    "winnow_score": winnow((a, b)),
                    "ast_score": ast_score(profiles.get(a, empty), profiles.get(b, empty)),
                    "embed_score": embedding((a, b)),
                    "flagged": False,
                    "matched_regions": _ast_regions(profiles.get(a, empty), profiles.get(b, empty)),
                    "explanation": "",
                }
                for a, b in candidates
            ],
        )

    n = len(_submission_ids(session, batch_id))
    batch = _lock_batch(session, batch_id)
    if batch is None:
        raise _BatchGone
    batch.pairs_possible = n * (n - 1) // 2
    batch.pairs_checked = len(candidates)
    batch.pairs_from_fingerprints = sum(s.fingerprints for s in candidates.values())
    batch.pairs_from_neighbours = sum(s.neighbours for s in candidates.values())
    session.commit()
    _report(
        session,
        batch_id,
        BatchStatus.COMPARING,
        f"Scored {batch.pairs_checked} of {batch.pairs_possible} possible pairs "
        f"({batch.pairs_possible - batch.pairs_checked} skipped): "
        f"{batch.pairs_from_fingerprints} from shared fingerprints, "
        f"{batch.pairs_from_neighbours} from nearest neighbours. "
        "Later stages are not implemented yet.",
        1.0,
    )


def run_pipeline(batch_id: int, embedder: Embedder | None = None) -> None:
    """Process one batch. Safe to run again: results are replaced, never appended.

    ``embedder`` overrides the configured model (tests use a fake one).
    """
    settings = get_settings()
    with Session(get_engine()) as session:
        try:
            if not _extract_stage(session, batch_id, settings):
                return
            batch = session.get_one(Batch, batch_id)
            assignment = session.get_one(Assignment, batch.assignment_id)
            language = SourceLanguage(assignment.language.value)
            starter_code = assignment.starter_code
            _parse_stage(session, batch_id, language, starter_code, settings)
            _fingerprint_stage(session, batch_id, language, starter_code, settings)
            _embed_stage(session, batch_id, language, starter_code, settings, embedder)
            _compare_stage(session, batch_id, settings)
        except _BatchGone:
            session.rollback()
            logger.info("Batch %s was deleted during processing", batch_id)
        except ArchiveRejected as exc:
            _fail(session, batch_id, str(exc))
        except Exception:
            logger.exception("Pipeline failed for batch %s", batch_id)
            _fail(session, batch_id, "Internal error while processing the batch")
            raise
