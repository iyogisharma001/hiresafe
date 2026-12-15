# Learning notes

## M0: Scaffold

**What was built.** A monorepo with a Next.js website (`apps/web`), a FastAPI service (`services/api`), a
Procrastinate background worker, and PostgreSQL, all started by one command: `docker compose up --build -d`.
Alembic creates the first table, `checks`, plus Procrastinate's job tables. The API has `/health` (the process
is up) and `/ready` (the database answers). Every error uses the same JSON shape with a request ID. GitHub Actions
runs lint, type checks, tests and builds for both apps, then starts the whole stack and calls the health URLs.

**Why this way.** Postgres does three jobs (data, job queue, and later vector search), so there is less to run
and less to break than with Redis or a separate vector database. The worker uses the same code image as the API,
so the two cannot drift apart. A separate migration step runs before the API and worker start. The web app's
TypeScript types are generated from the API's OpenAPI schema, so a renamed field breaks the build instead of
breaking in production.

**Likely interview questions**

1. *Why is there both `/health` and `/ready`?*
   `/health` says the process is alive, so it does not touch the database; a restart would not fix a database
   outage. `/ready` checks the database, so traffic is only sent to an instance that can actually serve it.
2. *Why use Postgres as the job queue instead of Redis?*
   At this scale Postgres is fast enough. It means one fewer service, and a job can be created in the same
   transaction as the data it works on, so you never get a job for a row that was rolled back.
3. *How do you keep the frontend and backend in sync?*
   FastAPI produces an OpenAPI schema from the Pydantic models. A script saves it, `openapi-typescript`
   generates TypeScript types from it, and CI fails if the committed files are out of date.
