"""Request dependencies and ownership checks.

Objects owned by someone else answer 404, exactly like missing ones, so ids
cannot be used to discover other instructors' data.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.auth import read_token
from core.config import get_settings
from core.db import get_session
from core.models import Assignment, Batch, Course, PairResult, User

SessionDep = Annotated[Session, Depends(get_session)]


def _unauthenticated() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")


def current_user_id(request: Request) -> int:
    """Identity from the cookie alone; touches no database."""
    token = request.cookies.get(get_settings().cookie_name)
    user_id = read_token(token) if token else None
    if user_id is None:
        raise _unauthenticated()
    return user_id


def current_user(user_id: Annotated[int, Depends(current_user_id)], session: SessionDep) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise _unauthenticated()
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def _found[T](obj: T | None, what: str) -> T:
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")
    return obj


def owned_course(course_id: int, user: CurrentUser, session: SessionDep) -> Course:
    query = select(Course).where(Course.id == course_id, Course.owner_id == user.id)
    return _found(session.scalar(query), "Course")


def owned_assignment(assignment_id: int, user: CurrentUser, session: SessionDep) -> Assignment:
    query = (
        select(Assignment)
        .join(Course)
        .where(Assignment.id == assignment_id, Course.owner_id == user.id)
    )
    return _found(session.scalar(query), "Assignment")


def owned_batch_query(batch_id: int, user_id: int) -> Select[Batch]:
    return (
        select(Batch)
        .join(Assignment, Batch.assignment_id == Assignment.id)
        .join(Course, Assignment.course_id == Course.id)
        .where(Batch.id == batch_id, Course.owner_id == user_id)
    )


def owned_batch(batch_id: int, user: CurrentUser, session: SessionDep) -> Batch:
    return _found(session.scalar(owned_batch_query(batch_id, user.id)), "Batch")


def owned_pair(pair_id: int, user: CurrentUser, session: SessionDep) -> PairResult:
    query = (
        select(PairResult)
        .join(Batch, PairResult.batch_id == Batch.id)
        .join(Assignment, Batch.assignment_id == Assignment.id)
        .join(Course, Assignment.course_id == Course.id)
        .where(PairResult.id == pair_id, Course.owner_id == user.id)
    )
    return _found(session.scalar(query), "Pair")


OwnedCourse = Annotated[Course, Depends(owned_course)]
OwnedAssignment = Annotated[Assignment, Depends(owned_assignment)]
OwnedBatch = Annotated[Batch, Depends(owned_batch)]
OwnedPair = Annotated[PairResult, Depends(owned_pair)]
