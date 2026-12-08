"""Benchmark results (SPEC 8)."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import CurrentUser, SessionDep
from app.schemas import EvalRunOut
from core.models import EvalRun

router = APIRouter(prefix="/eval", tags=["eval"])


@router.get("/latest", response_model=EvalRunOut)
def latest(_: CurrentUser, session: SessionDep) -> EvalRun:
    """The most recent benchmark run. Runs are not private, but the API is login-only."""
    run = session.scalar(select(EvalRun).order_by(EvalRun.created_at.desc(), EvalRun.id.desc()))
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No benchmark has been run yet")
    return run
