# Doppel

Code plagiarism detector for programming assignments. See [SPEC.md](SPEC.md) for scope and design.

**Status:** project skeleton only; no detection features yet.

## Requirements

Python 3.12, Node.js 20.9+, Docker.

## Setup

All commands start from the repo root.

```sh
cp .env.example .env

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

## Checks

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
Uploads are not implemented yet. The design is that uploads are stored privately and kept
until the instructor deletes the batch, which removes both code and results. There is no
automatic expiry.
