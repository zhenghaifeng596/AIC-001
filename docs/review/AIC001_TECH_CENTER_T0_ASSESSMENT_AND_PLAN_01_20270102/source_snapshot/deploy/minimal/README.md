# AIC-001 minimal A1 runtime

Scope: **A1-MINIMAL-RUNTIME-01 only** — PostgreSQL and FastAPI for an independent local
database. This is not the final deployment and does not run a Worker, n8n, Redis, FFmpeg,
AI model calls, or publishing.

## Files

- `compose.yaml`: two services only (`db`, `api`); PostgreSQL is not published to the host.
  API is published only at `127.0.0.1:8000`.
- `api.Dockerfile`: builds the API from the existing code and migrations; no business code changes.
- `.env.example`: variable names and placeholders only. Real values are never committed.
- `.env` (local, ignored): generated runtime-only local database password and JWT secret.

The database port is mapped only to `127.0.0.1:55433` so a host-side API fallback can reach it
without exposing PostgreSQL beyond loopback. The Dockerfile is prepared but this A1 run uses
the existing `.venv` for the API because Docker Hub Python base-image metadata was unreachable.

## Start (only after the relevant approval/window)

```sh
cd <PROJECT_ROOT>
# A1 actually used:
docker compose --env-file deploy/minimal/.env -f deploy/minimal/compose.yaml up -d db
# API: existing .venv uvicorn with DATABASE_URL host overridden to 127.0.0.1:55433; not the api service.
```

The one-off migration uses the existing **0001/0002** migration files. A1 ran it from the
existing `.venv` because the API image could not be built; the equivalent container command is:

```sh
docker compose --env-file deploy/minimal/.env -f deploy/minimal/compose.yaml \
  run --rm api alembic -c /app/database/alembic.ini upgrade head
```

Do not expose port 8000 outside loopback. Do not add a Worker/n8n/Redis/provider to this A1 stack.
Do not use `docker compose down -v`: the named PostgreSQL volume is independent persistent data.
Do not expose the PostgreSQL loopback port beyond 127.0.0.1.

## Stop without deleting data

```sh
docker compose --env-file deploy/minimal/.env -f deploy/minimal/compose.yaml stop
```

The A1 evidence, acceptance report, and write timeline are under
`docs/review/AIC001_A1_MINIMAL_RUNTIME_01_20261229/` (new files only).
