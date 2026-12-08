"""FastAPI entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from app.auth import jwt_secret
from app.middleware import BodySizeLimitMiddleware
from app.routes import auth, batches, courses, eval, results


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    jwt_secret()  # refuse to start without a usable signing key
    yield


app = FastAPI(title="Doppel API", lifespan=lifespan)
app.add_middleware(BodySizeLimitMiddleware)

api = APIRouter(prefix="/api")
for module in (auth, courses, batches, results, eval):
    api.include_router(module.router)
app.include_router(api)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness check; deliberately does not touch Postgres or Redis."""
    return {"status": "ok"}
