"""Instructor registration and cookie sessions."""

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import create_token, hash_password, verify_password
from app.deps import CurrentUser, SessionDep
from app.schemas import LoginIn, RegisterIn, UserOut
from core.config import get_settings
from core.models import Role, User

router = APIRouter(prefix="/auth", tags=["auth"])


def _start_session(response: Response, user: User) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.cookie_name,
        create_token(user.id),
        max_age=settings.jwt_ttl_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, response: Response, session: SessionDep) -> User:
    user = User(
        name=body.name,
        email=body.email,
        password_hash=hash_password(body.password),
        role=Role.INSTRUCTOR,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:  # the unique constraint also covers concurrent requests
        raise HTTPException(status.HTTP_409_CONFLICT, "Email is already registered") from exc
    _start_session(response, user)
    return user


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, session: SessionDep) -> User:
    user = session.scalar(select(User).where(User.email == body.email))
    if not verify_password(body.password, user.password_hash if user else None) or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    _start_session(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        settings.cookie_name,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
