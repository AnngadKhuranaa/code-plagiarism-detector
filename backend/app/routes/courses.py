"""Courses and the assignments inside them."""

from collections.abc import Sequence

from fastapi import APIRouter, status
from sqlalchemy import select

from app.deps import CurrentUser, OwnedAssignment, OwnedCourse, SessionDep
from app.schemas import (
    AssignmentIn,
    AssignmentOut,
    AssignmentPatch,
    CourseDetail,
    CourseIn,
    CourseOut,
)
from core.models import Assignment, Course

router = APIRouter(tags=["courses"])


@router.get("/courses", response_model=list[CourseOut])
def list_courses(user: CurrentUser, session: SessionDep) -> Sequence[Course]:
    query = select(Course).where(Course.owner_id == user.id).order_by(Course.id)
    return session.scalars(query).all()


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(body: CourseIn, user: CurrentUser, session: SessionDep) -> Course:
    course = Course(owner_id=user.id, **body.model_dump())
    session.add(course)
    session.commit()
    return course


@router.get("/courses/{course_id}", response_model=CourseDetail)
def get_course(course: OwnedCourse) -> Course:
    return course


@router.post(
    "/courses/{course_id}/assignments",
    response_model=AssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_assignment(body: AssignmentIn, course: OwnedCourse, session: SessionDep) -> Assignment:
    assignment = Assignment(
        course_id=course.id,
        title=body.title,
        language=body.language,
        starter_code=body.starter_code,
        thresholds=body.thresholds.model_dump(exclude_none=True) if body.thresholds else None,
    )
    session.add(assignment)
    session.commit()
    return assignment


@router.get("/assignments/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment: OwnedAssignment) -> Assignment:
    return assignment


@router.patch("/assignments/{assignment_id}", response_model=AssignmentOut)
def update_assignment(
    body: AssignmentPatch, assignment: OwnedAssignment, session: SessionDep
) -> Assignment:
    for field, value in body.model_dump(exclude_unset=True, exclude={"thresholds"}).items():
        setattr(assignment, field, value)
    if "thresholds" in body.model_fields_set:
        assignment.thresholds = (
            body.thresholds.model_dump(exclude_none=True) if body.thresholds else None
        )
    session.commit()
    return assignment
