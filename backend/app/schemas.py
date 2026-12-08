"""Request and response bodies."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from app.auth import BCRYPT_MAX_BYTES
from core.config import get_settings
from core.models import BatchStatus, Language, ReviewStatus, Role


def _no_nul(value: str) -> str:
    if "\x00" in value:  # PostgreSQL cannot store it
        raise ValueError("must not contain null characters")
    return value


def _text(max_length: int) -> object:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


Name = Annotated[str, _text(200), AfterValidator(_no_nul)]
ShortText = Annotated[str, _text(50), AfterValidator(_no_nul)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(Request):
    name: Name
    email: Email
    password: Annotated[str, AfterValidator(_no_nul)]

    @field_validator("password")
    @classmethod
    def _length(cls, value: str) -> str:
        minimum = get_settings().password_min_length
        if len(value) < minimum:
            raise ValueError(f"must be at least {minimum} characters")
        if len(value.encode()) > BCRYPT_MAX_BYTES:
            raise ValueError(f"must be at most {BCRYPT_MAX_BYTES} bytes")
        return value


class LoginIn(Request):
    email: Email
    password: str = Field(max_length=1000)


class UserOut(Response):
    id: int
    name: str
    email: str
    role: Role


class CourseIn(Request):
    name: Name
    code: ShortText
    term: ShortText


class CourseOut(Response):
    id: int
    name: str
    code: str
    term: str


class Thresholds(Request):
    """Per-assignment overrides of the configured defaults."""

    flag_threshold: float | None = Field(None, ge=0, le=1)


def _starter_code(value: str) -> str:
    limit = get_settings().max_starter_code_chars
    if len(value) > limit:
        raise ValueError(f"must be at most {limit} characters")
    return _no_nul(value)


StarterCode = Annotated[str, AfterValidator(_starter_code)]


def _supported(value: Language) -> Language:
    if value is Language.JAVA:
        raise ValueError("Java is not supported yet")
    return value


class AssignmentIn(Request):
    title: Name
    language: Annotated[Language, AfterValidator(_supported)]
    starter_code: StarterCode | None = None
    thresholds: Thresholds | None = None


class AssignmentPatch(Request):
    """Omitted fields are left alone; null clears starter code or thresholds."""

    title: Name | None = None
    starter_code: StarterCode | None = None
    thresholds: Thresholds | None = None

    @field_validator("title")
    @classmethod
    def _title_not_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("cannot be null")
        return value


class AssignmentOut(Response):
    id: int
    course_id: int
    title: str
    language: Language
    starter_code: str | None
    thresholds: Thresholds | None


class AssignmentSummary(Response):
    id: int
    title: str
    language: Language


class CourseDetail(CourseOut):
    assignments: list[AssignmentSummary]


class SkippedFileOut(BaseModel):
    path: str
    reason: str


class BatchOut(Response):
    id: int
    assignment_id: int
    status: BatchStatus
    progress: int
    stage_message: str | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class PairStats(BaseModel):
    """How many of the n(n-1)/2 possible pairs candidate generation let through."""

    possible: int
    checked: int
    skipped: int
    from_fingerprints: int
    from_neighbours: int


class BatchDetail(BatchOut):
    submission_count: int
    skipped_files: list[SkippedFileOut]
    pairs: PairStats | None  # null until the Compare stage has run


class ProgressEvent(Response):
    status: BatchStatus
    progress: int
    stage_message: str | None
    error: str | None


class EvalRunOut(Response):
    id: int
    created_at: datetime
    dataset: dict[str, Any]
    metrics: dict[str, Any]
    fusion: dict[str, Any]
    report: str


class ReviewIn(Request):
    """Replaces the review wholesale: a null or missing note clears the old one."""

    status: ReviewStatus
    note: Annotated[str, AfterValidator(_no_nul)] | None = None

    @field_validator("note")
    @classmethod
    def _note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        limit = get_settings().max_review_note_chars
        if len(value) > limit:
            raise ValueError(f"must be at most {limit} characters")
        return value.strip() or None


class PairScores(BaseModel):
    winnow: float
    ast: float | None
    embed: float | None
    final: float | None


class PairSummary(BaseModel):
    id: int
    sub_a: int
    sub_b: int
    student_a: str
    student_b: str
    scores: PairScores
    flagged: bool
    review_status: ReviewStatus
    review_note: str | None


class PairPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[PairSummary]


class RegionOut(BaseModel):
    file_a: str
    lines_a: list[int]
    file_b: str
    lines_b: list[int]
    detector: str


class FileOut(Response):
    path: str
    content: str
    lang: Language


class SubmissionOut(BaseModel):
    id: int
    student_key: str
    loc: int
    parse_ok: bool | None
    files: list[FileOut]


class PairDetail(BaseModel):
    id: int
    batch_id: int
    course_name: str
    course_code: str
    assignment_title: str
    a: SubmissionOut
    b: SubmissionOut
    scores: PairScores
    flagged: bool
    regions: list[RegionOut]
    explanation: str
    review_status: ReviewStatus
    review_note: str | None
    reviewed_by: int | None


class ClusterMember(BaseModel):
    id: int
    student_key: str


class ClusterEdge(BaseModel):
    pair_id: int
    a: int
    b: int
    score: float | None


class ClusterOut(BaseModel):
    id: int
    size: int
    max_score: float
    members: list[ClusterMember]
    edges: list[ClusterEdge]  # flagged pairs inside the cluster, for drawing the graph


class HistogramBin(BaseModel):
    low: float
    high: float
    count: int


class BatchStats(BaseModel):
    submissions: int
    pairs: PairStats | None  # possible / checked / skipped; null until Compare has run
    flagged: int
    clusters: int
    review: dict[ReviewStatus, int]
    histogram: list[HistogramBin]  # final_score of every checked pair


class StudentView(BaseModel):
    submission: SubmissionOut
    cluster_id: int | None
    pairs: list[PairSummary]  # all pairs involving this student, highest score first
