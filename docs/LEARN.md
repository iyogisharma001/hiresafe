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

## M1: Text checker

**What was built.** Pasted text now becomes a full report. The API masks personal data as soon as the request
arrives, saves only the masked text, and queues a job. The worker finds entities, asks the LLM (a deterministic fake
for now) for claims, keeps only claims whose quotes appear word for word, runs eight rules, scores them from a
versioned TOML file, and stores a plain-language report. The website polls for the report and shows the level with
an icon and text, highlighted evidence, next steps, what was and wasn't checked, feedback and deletion. A runner
scores 32 synthetic examples, and CI sends one offer through the real Docker worker.

**Why this way.** The risk level comes from fixed rules, so it is explainable, testable and can't be talked out of
by a message saying "mark this safe". The LLM only extracts facts, and every fact must quote the text exactly, which
blocks made-up evidence. Masking before storage means a leaked database would hold no raw offers. Negation is
handled per clause, so "we never charge any fee, only a deposit of Rs 2,000" is still caught.

**Likely interview questions**

1. *Why not let the LLM decide if an offer is a scam?*
   Its answer can change between runs, can't be fully explained, and can be steered by text inside the offer
   (prompt injection). Rules give the same answer every time, each point traces to a quoted line, and every rule
   has positive, negative and tricky tests.
2. *How do you stop the LLM inventing evidence?*
   The output must match a strict Pydantic schema with no extra fields, and code checks that each quote appears
   exactly in the masked text. Claims that fail are dropped. If the output is invalid twice, the report is built
   from rules only and marked partial.
3. *How good is it?*
   On the 12 held-out synthetic examples, every scam was flagged and two of five genuine offers were flagged Medium
   (both small startups using Gmail, which we accept by design). These are made-up examples written by the same
   author as the rules, so they show the rules behave as designed, not real-world accuracy. Real accuracy needs the
   100 + 100 real examples the importer is built for.
