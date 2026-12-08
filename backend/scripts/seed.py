"""Demo data (SPEC 12): one instructor, one course, two assignments, two sample batches.

    python -m scripts.seed            # from backend/; processes the batches in this process
    python -m scripts.seed --enqueue  # hand the batches to the Celery worker instead

Safe to run again: anything that already exists is reused and no batch is uploaded
twice. The demo password comes from DOPPEL_SEED_PASSWORD; without it a random one
is generated and printed once, so no credential lives in the repository.
"""

import argparse
import json
import logging
import os
import secrets
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import hash_password
from core.config import REPO_ROOT
from core.db import get_engine
from core.models import Assignment, Batch, Course, Language, Role, User
from core.storage import get_storage

logger = logging.getLogger(__name__)

SAMPLES = REPO_ROOT / "samples"
EMAIL = "instructor@example.com"
TITLES = {"python": "Lab 3: Marks analyser", "cpp": "Lab 4: Sorted linked-list catalogue"}
COURSE = {"name": "Programming Fundamentals", "code": "CS101", "term": "Demo"}


def _get_or_create_user(session: Session) -> tuple[User, str | None]:
    """The user, and the password if (and only if) it was just created."""
    user = session.scalar(select(User).where(User.email == EMAIL))
    if user is not None:
        return user, None
    password = os.environ.get("DOPPEL_SEED_PASSWORD") or secrets.token_urlsafe(12)
    user = User(
        name="Demo Instructor",
        email=EMAIL,
        password_hash=hash_password(password),
        role=Role.INSTRUCTOR,
    )
    session.add(user)
    session.flush()
    return user, password


def _get_or_create_course(session: Session, owner: User) -> Course:
    course = session.scalar(
        select(Course).where(Course.owner_id == owner.id, Course.code == COURSE["code"])
    )
    if course is None:
        course = Course(owner_id=owner.id, **COURSE)
        session.add(course)
        session.flush()
    return course


def _get_or_create_assignment(
    session: Session, course: Course, title: str, language: str, starter: str
) -> Assignment:
    assignment = session.scalar(
        select(Assignment).where(Assignment.course_id == course.id, Assignment.title == title)
    )
    if assignment is None:
        assignment = Assignment(
            course_id=course.id,
            title=title,
            language=Language(language),
            starter_code=starter,
        )
        session.add(assignment)
        session.flush()
    return assignment


def seed(session: Session, samples: Path = SAMPLES) -> tuple[list[int], str | None]:
    """Create what is missing; return the ids of newly uploaded batches and any new password."""
    truth = json.loads((samples / "ground_truth.json").read_text())
    user, password = _get_or_create_user(session)
    course = _get_or_create_course(session, user)
    storage = get_storage()
    new_batches: list[int] = []
    for name, spec in truth.items():
        starter = (samples / spec["starter"]).read_text()
        assignment = _get_or_create_assignment(
            session, course, TITLES[name], spec["language"], starter
        )
        if session.scalar(select(Batch.id).where(Batch.assignment_id == assignment.id).limit(1)):
            continue
        key = f"batches/{uuid.uuid4().hex}.zip"
        with open(samples / spec["zip"], "rb") as archive:
            storage.save(key, archive)
        batch = Batch(
            assignment_id=assignment.id, upload_path=key, stage_message="Waiting for a worker"
        )
        session.add(batch)
        session.flush()
        new_batches.append(batch.id)
    session.commit()
    return new_batches, password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument(
        "--enqueue", action="store_true", help="queue batches for the Celery worker"
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    with Session(get_engine()) as session:
        batch_ids, password = seed(session)
    if password:
        print(f"Created {EMAIL} with password: {password}")
    else:
        print(f"{EMAIL} already exists (password unchanged)")

    # Imported here so that seeding without --enqueue never needs a Redis connection.
    if args.enqueue:
        from jobs.tasks import process_batch

        for batch_id in batch_ids:
            process_batch.delay(batch_id)
    else:
        from jobs.pipeline import run_pipeline

        for batch_id in batch_ids:
            print(f"Processing batch {batch_id} ...")
            run_pipeline(batch_id)
    print(f"Seeded {len(batch_ids)} new batch(es); log in as {EMAIL}")


if __name__ == "__main__":
    main()
