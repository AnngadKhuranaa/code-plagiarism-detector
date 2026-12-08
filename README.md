# Doppel

Code plagiarism detector for programming assignments. See [SPEC.md](SPEC.md) for scope and design.

**Status:** the whole detection pipeline runs: upload, safe extraction, parsing with AST
profiles, winnowing with starter-code exclusion, UniXcoder embeddings, candidate pairs
(shared fingerprints + nearest neighbours), three scores, fused by a logistic regression
fitted on the benchmark, merged matched regions, explanations and clusters; a batch ends
as `DONE`. No results API or UI yet.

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

Download the embedding model once (about 500 MB, into the Hugging Face cache). Only model
weights are downloaded; no student code leaves the machine. Afterwards you can set
`DOPPEL_EMBED_LOCAL_FILES_ONLY=true` so workers never contact the Hub:

```sh
cd backend && python -m jobs.embedder && cd ..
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
celery -A jobs.celery_app worker -l info --concurrency 1
```

If port 8000 is taken, add `--port 8001` to the uvicorn command.

Each worker process loads its own copy of the model (about 0.5 GB of RAM), so keep worker
concurrency low.

Web:

```sh
cd web && npm run dev                  # http://localhost:3000
```

Check that the worker is wired up (from `backend/`, with the worker running):

```sh
python -c "from jobs.tasks import ping; print(ping.delay().get(timeout=10))"   # pong
```

## Sample data

[samples/](samples/README.md) has a Python and a C++ class (21 and 20 submissions) with
planted copies at obfuscation levels L1 to L6, starter code and an answer key. Create an
assignment with the matching starter file and upload `samples/python_lab3.zip` or
`samples/cpp_lab4.zip`.

## Benchmark

`backend/eval/` generates labelled plagiarism variants (levels L1 to L6) of the sample
solutions, measures each detector and the fusion, and fits the fusion weights:

```sh
cd backend
python -m eval.run_benchmark                    # report + stored run (GET /api/eval/latest)
python -m eval.run_benchmark --update-config    # also write the fitted fusion defaults
```

The latest report is [backend/eval/reports/benchmark.md](backend/eval/reports/benchmark.md).
Your `.env` overrides code defaults: after `--update-config`, copy the `DOPPEL_FUSION_*`
and `DOPPEL_FLAG_THRESHOLD` lines from `.env.example`.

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

Tests use a fake embedder. To also run the real-model tests: `DOPPEL_TEST_REAL_MODEL=1 pytest
tests/test_unixcoder.py`.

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
