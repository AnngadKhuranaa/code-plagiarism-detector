# Doppel

Code plagiarism detector for programming assignments. See [SPEC.md](SPEC.md) for scope and design.

**Status:** accounts, courses, assignments, zip upload, and the Extract, Parse (with AST
profiles), Fingerprint (winnowing with starter-code exclusion) and Compare stages, which
produce `winnow_score` and `ast_score`. Embeddings, fusion and clusters are not implemented
yet, so a processed batch stops at `COMPARING` (90%).

## Requirements

Python 3.12, Node.js 20.9+, Docker.

## Setup

All commands start from the repo root.

```sh
cp .env.example .env
# then set DOPPEL_JWT_SECRET in .env:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cd ..

cd web && npm install && cd ..
```

## Run

Infrastructure (Postgres + pgvector on port 5440, Redis on 6390, both bound to localhost):

```sh
docker compose --env-file .env -f infra/docker-compose.yml up -d
```

Database migrations, API and worker (each in `backend/` with the venv active):

```sh
alembic upgrade head
uvicorn app.main:app --reload          # http://127.0.0.1:8000/healthz
celery -A jobs.celery_app worker -l info
```

If port 8000 is taken, add `--port 8001` to the uvicorn command.

Web:

```sh
cd web && npm run dev                  # http://localhost:3000
```

Check that the worker is wired up (from `backend/`, with the worker running):

```sh
python -c "from jobs.tasks import ping; print(ping.delay().get(timeout=10))"   # pong
```

## Try the API

With the API and worker running (set `API` if you changed the port):

```sh
API=http://127.0.0.1:8000/api
curl -c jar -H 'content-type: application/json' $API/auth/register \
  -d '{"name":"Demo","email":"demo@example.com","password":"a long password"}'
curl -b jar -H 'content-type: application/json' $API/courses \
  -d '{"name":"DSA","code":"CS201","term":"Fall"}'
curl -b jar -H 'content-type: application/json' $API/courses/1/assignments \
  -d '{"title":"Lab 1","language":"PYTHON"}'
curl -b jar -F file=@submissions.zip $API/assignments/1/batches
curl -b jar -N $API/batches/1/events      # live progress (Ctrl-C to stop)
curl -b jar $API/batches/1                # submission count and skipped files
```

## Checks

Database tests use a throwaway `doppel_test` database on the compose PostgreSQL and are
skipped if it is not running.

```sh
cd backend && ruff check . && ruff format --check . && mypy . && pytest
cd web && npm run lint && npm run build
```

## Configuration

Every parameter is defined in [backend/core/config.py](backend/core/config.py) and can be
overridden with a `DOPPEL_` environment variable (see [.env.example](.env.example)).
Apart from `k` and `w`, the detection defaults are untuned starting values.

## Privacy and retention

Student code is processed only on our own servers and is never sent to external services.
Uploads are stored privately (`backend/var/uploads` in development) and extracted source is
stored in PostgreSQL. Both are kept until deleted; there is no automatic expiry, and the
batch delete endpoint is not implemented yet.
