"""Results of a processed batch: pairs, review, clusters, students, stats and CSV export."""

import csv
import io
from collections.abc import Iterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.deps import CurrentUser, OwnedBatch, OwnedPair, SessionDep
from app.routes.batches import pair_stats
from app.schemas import (
    BatchStats,
    ClusterEdge,
    ClusterMember,
    ClusterOut,
    HistogramBin,
    PairDetail,
    PairPage,
    PairScores,
    PairSummary,
    RegionOut,
    ReviewIn,
    StudentView,
    SubmissionOut,
)
from core.config import get_settings
from core.db import get_engine
from core.models import (
    Assignment,
    Batch,
    Cluster,
    Course,
    PairResult,
    ReviewStatus,
    Submission,
)

router = APIRouter(tags=["results"])

SubA = aliased(Submission)
SubB = aliased(Submission)

SORT_COLUMNS = {
    "final_score": PairResult.final_score,
    "winnow_score": PairResult.winnow_score,
    "ast_score": PairResult.ast_score,
    "embed_score": PairResult.embed_score,
}
SortKey = Literal[
    "final_score", "-final_score", "winnow_score", "-winnow_score",
    "ast_score", "-ast_score", "embed_score", "-embed_score",
]  # fmt: skip


class PairFilters:
    """Query parameters shared by the pairs list and the CSV export."""

    def __init__(
        self,
        flagged: bool | None = None,
        min_score: Annotated[float | None, Query(ge=0, le=1)] = None,
        review_status: ReviewStatus | None = None,
        student: Annotated[str | None, Query(max_length=500)] = None,
        sort: SortKey = "-final_score",
    ) -> None:
        self.flagged = flagged
        self.min_score = min_score
        self.review_status = review_status
        self.student = student
        self.sort = sort


Filters = Annotated[PairFilters, Depends()]


def _pairs_query(batch_id: int, f: PairFilters) -> Select[PairResult, str, str]:
    query = (
        select(PairResult, SubA.student_key, SubB.student_key)
        .join(SubA, PairResult.sub_a == SubA.id)
        .join(SubB, PairResult.sub_b == SubB.id)
        .where(PairResult.batch_id == batch_id)
    )
    if f.flagged is not None:
        query = query.where(PairResult.flagged.is_(f.flagged))
    if f.min_score is not None:
        query = query.where(PairResult.final_score >= f.min_score)
    if f.review_status is not None:
        query = query.where(PairResult.review_status == f.review_status)
    if f.student is not None:
        query = query.where(or_(SubA.student_key == f.student, SubB.student_key == f.student))
    column = SORT_COLUMNS[f.sort.lstrip("-")]
    ordering = column.desc() if f.sort.startswith("-") else column.asc()
    # Unscored pairs sort last either way; the id makes pages stable between requests.
    return query.order_by(ordering.nulls_last(), PairResult.id)


def _scores(pair: PairResult) -> PairScores:
    return PairScores(
        winnow=pair.winnow_score,
        ast=pair.ast_score,
        embed=pair.embed_score,
        final=pair.final_score,
    )


def _summary(pair: PairResult, key_a: str, key_b: str) -> PairSummary:
    return PairSummary(
        id=pair.id,
        sub_a=pair.sub_a,
        sub_b=pair.sub_b,
        student_a=key_a,
        student_b=key_b,
        scores=_scores(pair),
        flagged=pair.flagged,
        review_status=pair.review_status,
        review_note=pair.review_note,
    )


@router.get("/batches/{batch_id}/pairs", response_model=PairPage)
def list_pairs(
    batch: OwnedBatch,
    session: SessionDep,
    filters: Filters,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PairPage:
    settings = get_settings()
    limit = min(limit or settings.pairs_page_size, settings.pairs_max_page_size)
    query = _pairs_query(batch.id, filters)
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = session.execute(query.limit(limit).offset(offset)).all()
    return PairPage(
        total=total or 0,
        limit=limit,
        offset=offset,
        items=[_summary(pair, a, b) for pair, a, b in rows],
    )


def _submission_out(submission: Submission) -> SubmissionOut:
    return SubmissionOut.model_validate(
        {
            "id": submission.id,
            "student_key": submission.student_key,
            "loc": submission.loc,
            "parse_ok": submission.parse_ok,
            "files": submission.files,
        },
        from_attributes=True,
    )


@router.get("/pairs/{pair_id}", response_model=PairDetail)
def get_pair(pair: OwnedPair, session: SessionDep) -> PairDetail:
    a = session.get_one(Submission, pair.sub_a)
    b = session.get_one(Submission, pair.sub_b)
    course, assignment = session.execute(
        select(Course, Assignment)
        .join(Assignment, Assignment.course_id == Course.id)
        .join(Batch, Batch.assignment_id == Assignment.id)
        .where(Batch.id == pair.batch_id)
    ).one()
    return PairDetail(
        id=pair.id,
        batch_id=pair.batch_id,
        course_name=course.name,
        course_code=course.code,
        assignment_title=assignment.title,
        a=_submission_out(a),
        b=_submission_out(b),
        scores=_scores(pair),
        flagged=pair.flagged,
        regions=[RegionOut.model_validate(r) for r in pair.matched_regions],
        explanation=pair.explanation,
        review_status=pair.review_status,
        review_note=pair.review_note,
        reviewed_by=pair.reviewed_by,
    )


@router.patch("/pairs/{pair_id}/review", response_model=PairSummary)
def review_pair(
    body: ReviewIn, pair: OwnedPair, user: CurrentUser, session: SessionDep
) -> PairSummary:
    pair.review_status = body.status
    pair.review_note = body.note
    pair.reviewed_by = None if body.status is ReviewStatus.UNREVIEWED else user.id
    session.commit()
    keys = dict(
        session.execute(
            select(Submission.id, Submission.student_key).where(
                Submission.id.in_((pair.sub_a, pair.sub_b))
            )
        ).all()
    )
    return _summary(pair, keys[pair.sub_a], keys[pair.sub_b])


@router.get("/batches/{batch_id}/clusters", response_model=list[ClusterOut])
def list_clusters(batch: OwnedBatch, session: SessionDep) -> list[ClusterOut]:
    clusters = session.scalars(
        select(Cluster)
        .where(Cluster.batch_id == batch.id)
        .order_by(Cluster.max_score.desc(), Cluster.id)
    ).all()
    keys = dict(
        session.execute(
            select(Submission.id, Submission.student_key).where(Submission.batch_id == batch.id)
        ).all()
    )
    edges_by_member: dict[int, list[ClusterEdge]] = {}
    flagged = session.scalars(
        select(PairResult).where(PairResult.batch_id == batch.id, PairResult.flagged.is_(True))
    )
    for pair in flagged:
        edge = ClusterEdge(pair_id=pair.id, a=pair.sub_a, b=pair.sub_b, score=pair.final_score)
        edges_by_member.setdefault(pair.sub_a, []).append(edge)
    return [
        ClusterOut(
            id=cluster.id,
            size=len(cluster.member_ids),
            max_score=cluster.max_score,
            members=[ClusterMember(id=m, student_key=keys[m]) for m in sorted(cluster.member_ids)],
            edges=[
                e
                for m in cluster.member_ids
                for e in edges_by_member.get(m, ())
                if e.b in cluster.member_ids
            ],
        )
        for cluster in clusters
    ]


@router.get("/batches/{batch_id}/students/{student_key:path}", response_model=StudentView)
def student_view(student_key: str, batch: OwnedBatch, session: SessionDep) -> StudentView:
    submission = session.scalar(
        select(Submission).where(
            Submission.batch_id == batch.id, Submission.student_key == student_key
        )
    )
    if submission is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found")
    rows = session.execute(_pairs_query(batch.id, PairFilters(student=student_key))).all()
    cluster = session.scalar(
        select(Cluster.id).where(
            Cluster.batch_id == batch.id, Cluster.member_ids.contains([submission.id])
        )
    )
    return StudentView(
        submission=_submission_out(submission),
        cluster_id=cluster,
        pairs=[_summary(pair, a, b) for pair, a, b in rows],
    )


@router.get("/batches/{batch_id}/stats", response_model=BatchStats)
def batch_stats(batch: OwnedBatch, session: SessionDep) -> BatchStats:
    bins = get_settings().stats_histogram_bins
    submissions = session.scalar(
        select(func.count()).select_from(Submission).where(Submission.batch_id == batch.id)
    )
    flagged = session.scalar(
        select(func.count()).where(PairResult.batch_id == batch.id, PairResult.flagged.is_(True))
    )
    clusters = session.scalar(
        select(func.count()).select_from(Cluster).where(Cluster.batch_id == batch.id)
    )
    review = dict.fromkeys(ReviewStatus, 0)
    review_rows = session.execute(
        select(PairResult.review_status, func.count())
        .where(PairResult.batch_id == batch.id)
        .group_by(PairResult.review_status)
    ).all()
    review.update(dict(review_rows))

    # width_bucket gives 1..bins for [0, 1) and bins + 1 for exactly 1.0, which joins the last bin.
    bucket = func.least(func.width_bucket(PairResult.final_score, 0, 1, bins), bins)
    counts: dict[int, int] = dict(
        session.execute(
            select(bucket, func.count())
            .where(PairResult.batch_id == batch.id, PairResult.final_score.is_not(None))
            .group_by(bucket)
        ).all()
    )
    histogram = [
        HistogramBin(low=i / bins, high=(i + 1) / bins, count=counts.get(i + 1, 0))
        for i in range(bins)
    ]
    return BatchStats(
        submissions=submissions or 0,
        pairs=pair_stats(batch),
        flagged=flagged or 0,
        clusters=clusters or 0,
        review=review,
        histogram=histogram,
    )


CSV_COLUMNS = [
    "pair_id", "student_a", "student_b", "final_score", "winnow_score", "ast_score",
    "embed_score", "flagged", "review_status", "review_note", "explanation",
]  # fmt: skip


def _safe_cell(value: object) -> object:
    """Neutralise spreadsheet formulas: student keys and notes are untrusted text."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _csv_rows(batch_id: int, filters: PairFilters) -> Iterator[str]:
    """Own short-lived session, because the response outlives the request's session."""
    chunk = get_settings().csv_stream_chunk_rows
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    with Session(get_engine()) as session:
        stream = session.execute(_pairs_query(batch_id, filters).execution_options(yield_per=chunk))
        for n, (pair, key_a, key_b) in enumerate(stream, start=1):
            writer.writerow(
                [
                    _safe_cell(v)
                    for v in (
                        pair.id,
                        key_a,
                        key_b,
                        pair.final_score,
                        pair.winnow_score,
                        pair.ast_score,
                        pair.embed_score,
                        pair.flagged,
                        pair.review_status.value,
                        pair.review_note or "",
                        pair.explanation,
                    )
                ]  # fmt: skip
            )
            if n % chunk == 0:
                yield buffer.getvalue()
                buffer.seek(0)
                buffer.truncate()
    yield buffer.getvalue()


@router.get("/batches/{batch_id}/export.csv")
def export_csv(batch: OwnedBatch, filters: Filters) -> StreamingResponse:
    return StreamingResponse(
        _csv_rows(batch.id, filters),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="doppel-batch-{batch.id}.csv"'},
    )
