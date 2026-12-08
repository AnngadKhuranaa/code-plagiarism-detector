"""ORM models for the data model in SPEC section 6."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.config import EMBEDDING_DIM
from core.db import Base


class Role(StrEnum):
    INSTRUCTOR = "INSTRUCTOR"
    ADMIN = "ADMIN"


class Language(StrEnum):
    CPP = "CPP"
    PYTHON = "PYTHON"
    JAVA = "JAVA"


class BatchStatus(StrEnum):
    QUEUED = "QUEUED"
    EXTRACTING = "EXTRACTING"
    PARSING = "PARSING"
    FINGERPRINTING = "FINGERPRINTING"
    EMBEDDING = "EMBEDDING"
    COMPARING = "COMPARING"
    CLUSTERING = "CLUSTERING"
    DONE = "DONE"
    FAILED = "FAILED"


TERMINAL_STATUSES = frozenset({BatchStatus.DONE, BatchStatus.FAILED})


class ReviewStatus(StrEnum):
    UNREVIEWED = "UNREVIEWED"
    CONFIRMED = "CONFIRMED"
    CLEARED = "CLEARED"


def _enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """A VARCHAR with a CHECK constraint, which is easier to extend than a native enum."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=20,
        values_callable=lambda cls: [member.value for member in cls],
    )


def _fk(target: str) -> ForeignKey:
    return ForeignKey(target, ondelete="CASCADE")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[Role] = mapped_column(_enum(Role, "role"), default=Role.INSTRUCTOR)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(_fk("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(50))
    term: Mapped[str] = mapped_column(String(50))

    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="course", order_by="Assignment.id", passive_deletes=True
    )


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(_fk("courses.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    language: Mapped[Language] = mapped_column(_enum(Language, "language"))
    starter_code: Mapped[str | None] = mapped_column(Text)
    thresholds: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))

    course: Mapped[Course] = relationship(back_populates="assignments")


class Batch(Base):
    __tablename__ = "batches"
    __table_args__ = (CheckConstraint("progress BETWEEN 0 AND 100", name="ck_batches_progress"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(_fk("assignments.id"), index=True)
    upload_path: Mapped[str] = mapped_column(String(500))
    status: Mapped[BatchStatus] = mapped_column(
        _enum(BatchStatus, "batch_status"), default=BatchStatus.QUEUED
    )
    progress: Mapped[int] = mapped_column(default=0)
    stage_message: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    # [{"path": ..., "reason": ...}] for every archive entry that was not analysed.
    skipped_files: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    # Candidate generation: how many of the n(n-1)/2 pairs were actually scored.
    pairs_possible: Mapped[int | None]
    pairs_checked: Mapped[int | None]
    pairs_from_fingerprints: Mapped[int | None]
    pairs_from_neighbours: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("batch_id", "student_key", name="uq_submissions_batch_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(_fk("batches.id"))
    student_key: Mapped[str] = mapped_column(String(500))
    file_count: Mapped[int]
    loc: Mapped[int]
    parse_ok: Mapped[bool | None]  # NULL until the parse stage has run
    parse_errors: Mapped[str | None] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))

    files: Mapped[list["SubmissionFile"]] = relationship(
        cascade="all, delete-orphan", order_by="SubmissionFile.path", passive_deletes=True
    )


class SubmissionFile(Base):
    __tablename__ = "submission_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(_fk("submissions.id"), index=True)
    path: Mapped[str] = mapped_column(String(500))
    content: Mapped[str] = mapped_column(Text)
    lang: Mapped[Language] = mapped_column(_enum(Language, "file_language"))


class Fingerprint(Base):
    __tablename__ = "fingerprints"
    __table_args__ = (Index("ix_fingerprints_batch_hash", "batch_id", "hash"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # Denormalised from the submission so candidate generation can use one index.
    batch_id: Mapped[int] = mapped_column(_fk("batches.id"))
    hash: Mapped[int] = mapped_column(BigInteger)
    submission_id: Mapped[int] = mapped_column(_fk("submissions.id"), index=True)
    file_id: Mapped[int] = mapped_column(_fk("submission_files.id"), index=True)
    start_line: Mapped[int]
    end_line: Mapped[int]


class SubmissionEmbedding(Base):
    __tablename__ = "submission_embeddings"
    __table_args__ = (
        Index(
            "ix_submission_embeddings_vector_hnsw",
            "vector",
            postgresql_using="hnsw",
            postgresql_ops={"vector": "vector_cosine_ops"},
        ),
    )

    submission_id: Mapped[int] = mapped_column(
        _fk("submissions.id"), primary_key=True, autoincrement=False
    )
    # Denormalised so nearest-neighbour search filters on the indexed table itself.
    batch_id: Mapped[int] = mapped_column(_fk("batches.id"))
    vector: Mapped[Any] = mapped_column(Vector(EMBEDDING_DIM))


class AstProfile(Base):
    __tablename__ = "ast_profiles"

    submission_id: Mapped[int] = mapped_column(
        _fk("submissions.id"), primary_key=True, autoincrement=False
    )
    subtree_hashes: Mapped[dict[str, int]] = mapped_column(JSONB)  # hash -> occurrences
    # hash -> [[file path, start line, end line, node count], ...] for region mapping
    subtree_locations: Mapped[dict[str, list[list[Any]]]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )


class PairResult(Base):
    __tablename__ = "pair_results"
    __table_args__ = (
        CheckConstraint("sub_a < sub_b", name="ck_pair_results_order"),
        UniqueConstraint("batch_id", "sub_a", "sub_b", name="uq_pair_results_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(_fk("batches.id"))
    sub_a: Mapped[int] = mapped_column(_fk("submissions.id"), index=True)
    sub_b: Mapped[int] = mapped_column(_fk("submissions.id"), index=True)
    winnow_score: Mapped[float]
    ast_score: Mapped[float | None]  # NULL until that stage has run
    embed_score: Mapped[float | None]
    final_score: Mapped[float | None]
    flagged: Mapped[bool] = mapped_column(default=False)
    matched_regions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    explanation: Mapped[str] = mapped_column(Text, default="")
    review_status: Mapped[ReviewStatus] = mapped_column(
        _enum(ReviewStatus, "review_status"), default=ReviewStatus.UNREVIEWED
    )
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Cluster(Base):
    __tablename__ = "clusters"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(_fk("batches.id"), index=True)
    member_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger))  # submission ids
    max_score: Mapped[float]


class EvalRun(Base):
    """One benchmark run (SPEC 8): what was measured and the fusion it produced."""

    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    dataset: Mapped[dict[str, Any]] = mapped_column(JSONB)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    fusion: Mapped[dict[str, Any]] = mapped_column(JSONB)
    report: Mapped[str] = mapped_column(Text)  # the markdown report
