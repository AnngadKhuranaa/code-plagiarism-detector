"""Batch upload, status and live progress."""

import asyncio
import logging
import time
import uuid
import zipfile
from collections.abc import AsyncIterator, Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.deps import (
    OwnedAssignment,
    OwnedBatch,
    SessionDep,
    current_user_id,
    owned_batch_query,
)
from app.schemas import BatchDetail, BatchOut, PairStats, ProgressEvent
from core.config import get_settings
from core.db import get_engine
from core.models import TERMINAL_STATUSES, Batch, BatchStatus, Submission
from core.storage import get_storage
from jobs.tasks import process_batch

logger = logging.getLogger(__name__)
router = APIRouter(tags=["batches"])


def enqueue_batch(batch_id: int) -> None:
    process_batch.delay(batch_id)


@router.post(
    "/assignments/{assignment_id}/batches",
    response_model=BatchOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_batch(file: UploadFile, assignment: OwnedAssignment, session: SessionDep) -> Batch:
    limit = get_settings().max_zip_bytes
    if file.size is None or file.size > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Zip exceeds {limit} bytes")
    if not zipfile.is_zipfile(file.file):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is not a zip archive")

    storage = get_storage()
    key = f"batches/{uuid.uuid4().hex}.zip"  # the client's filename is never used
    storage.save(key, file.file)
    batch = Batch(
        assignment_id=assignment.id, upload_path=key, stage_message="Waiting for a worker"
    )
    session.add(batch)
    try:
        session.commit()
    except Exception:
        storage.delete(key)
        raise

    try:
        enqueue_batch(batch.id)  # after the commit, so the worker can see the row
    except Exception as exc:
        logger.exception("Could not enqueue batch %s", batch.id)
        batch.status = BatchStatus.FAILED
        batch.error = "The job queue is unavailable; please upload again"
        session.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, batch.error) from exc
    return batch


@router.get("/assignments/{assignment_id}/batches", response_model=list[BatchOut])
def list_batches(assignment: OwnedAssignment, session: SessionDep) -> Sequence[Batch]:
    query = select(Batch).where(Batch.assignment_id == assignment.id).order_by(Batch.id.desc())
    return session.scalars(query).all()


@router.get("/batches/{batch_id}", response_model=BatchDetail)
def get_batch(batch: OwnedBatch, session: SessionDep) -> BatchDetail:
    count = session.scalar(
        select(func.count()).select_from(Submission).where(Submission.batch_id == batch.id)
    )
    return BatchDetail.model_validate(
        {
            **BatchOut.model_validate(batch).model_dump(),
            "submission_count": count or 0,
            "skipped_files": batch.skipped_files,
            "pairs": pair_stats(batch),
        }
    )


def pair_stats(batch: Batch) -> PairStats | None:
    if batch.pairs_possible is None or batch.pairs_checked is None:
        return None
    return PairStats(
        possible=batch.pairs_possible,
        checked=batch.pairs_checked,
        skipped=batch.pairs_possible - batch.pairs_checked,
        from_fingerprints=batch.pairs_from_fingerprints or 0,
        from_neighbours=batch.pairs_from_neighbours or 0,
    )


def _read_progress(batch_id: int, user_id: int) -> ProgressEvent | None:
    """One short-lived session per poll, so open streams do not hold pool connections."""
    with Session(get_engine()) as session:
        batch = session.scalar(owned_batch_query(batch_id, user_id))
        return ProgressEvent.model_validate(batch) if batch else None


async def _progress_stream(
    request: Request, batch_id: int, user_id: int, first: ProgressEvent
) -> AsyncIterator[str]:
    """Emit "progress" whenever the batch changes, then "end" once it is finished.

    A stream that reaches its maximum age simply closes; EventSource reconnects.
    """
    settings = get_settings()
    deadline = time.monotonic() + settings.sse_max_seconds
    event: ProgressEvent | None = first
    sent: ProgressEvent | None = None
    last_write = time.monotonic()
    while event is not None:
        if event != sent:
            yield f"event: progress\ndata: {event.model_dump_json()}\n\n"
            sent, last_write = event, time.monotonic()
        elif time.monotonic() - last_write >= settings.sse_heartbeat_seconds:
            yield ": keep-alive\n\n"
            last_write = time.monotonic()
        if event.status in TERMINAL_STATUSES:
            break
        if time.monotonic() >= deadline:
            return
        await asyncio.sleep(settings.sse_poll_seconds)
        if await request.is_disconnected():
            return
        event = await run_in_threadpool(_read_progress, batch_id, user_id)
    yield "event: end\ndata: {}\n\n"


@router.get("/batches/{batch_id}/events")
async def batch_events(
    batch_id: int, request: Request, user_id: Annotated[int, Depends(current_user_id)]
) -> StreamingResponse:
    first = await run_in_threadpool(_read_progress, batch_id, user_id)
    if first is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Batch not found")
    return StreamingResponse(
        _progress_stream(request, batch_id, user_id, first),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/batches/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(batch: OwnedBatch, session: SessionDep) -> None:
    """Remove the uploaded zip, every stored file and all results of the batch.

    Allowed in any state: a worker still running notices the missing batch and stops.
    The archive goes first, so a failure leaves a batch that can be deleted again
    rather than orphaned student code.
    """
    get_storage().delete(batch.upload_path)
    session.delete(batch)  # database cascades remove submissions, files, pairs, clusters...
    session.commit()
