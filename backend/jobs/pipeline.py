"""Batch pipeline (SPEC 7). Only stage 1, Extract, is implemented so far."""

import logging
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from core.config import Settings, get_settings
from core.db import get_engine
from core.models import (
    Assignment,
    Batch,
    BatchStatus,
    Cluster,
    Language,
    PairResult,
    Submission,
    SubmissionFile,
)
from core.storage import get_storage
from detection.extract import ArchiveRejected, ExtractLimits, ExtractResult, extract_submissions

logger = logging.getLogger(__name__)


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


def _extract_stage(session: Session, batch_id: int, settings: Settings) -> None:
    batch = _lock_batch(session, batch_id)
    if batch is None:
        return
    batch.status = BatchStatus.EXTRACTING
    batch.progress = 0
    batch.stage_message = "Extracting archive"
    batch.error = None
    batch.finished_at = None
    batch.skipped_files = []
    assignment = session.get_one(Assignment, batch.assignment_id)
    language, upload_path = assignment.language, batch.upload_path
    session.commit()  # publish the status before the slow part

    with get_storage().local_path(upload_path) as path:
        result: ExtractResult = extract_submissions(
            path, source_extensions(language, settings), extract_limits(settings)
        )

    batch = _lock_batch(session, batch_id)
    if batch is None:  # deleted while we were reading the archive
        return
    skipped = [asdict(s) for s in result.skipped]
    if not result.submissions:
        _fail(session, batch_id, f"No {language.value} source files found in the archive", skipped)
        return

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
    batch.skipped_files = skipped
    batch.progress = settings.progress_after_extract
    batch.stage_message = (
        f"Extracted {len(result.submissions)} submissions, skipped {len(skipped)} files. "
        "Later stages are not implemented yet."
    )
    session.commit()


def run_pipeline(batch_id: int) -> None:
    """Process one batch. Safe to run again: results are replaced, never appended."""
    settings = get_settings()
    with Session(get_engine()) as session:
        try:
            _extract_stage(session, batch_id, settings)
        except ArchiveRejected as exc:
            _fail(session, batch_id, str(exc))
        except Exception:
            logger.exception("Pipeline failed for batch %s", batch_id)
            _fail(session, batch_id, "Internal error while processing the batch")
            raise
