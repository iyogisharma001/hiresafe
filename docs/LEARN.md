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

## M3: Launch readiness

**What was built.** Rate limits per IP and for the whole site, automatic deletion after 30 days, recovery of checks whose
worker died, a status page, secure headers, error pages, and production images tested in a real browser at 360 px. A
script proves no evaluation file is inside an image, and another backs up and restores the database. The worker can run
inside the API, so everything fits a free hosting plan.

**Why this way.** Limits are counted in Postgres in one statement, so parallel requests and restarts can't get around
them. We store a keyed hash of the IP, not the IP. Maintenance runs as periodic jobs in our own worker, so it does not
depend on what the host offers. Expired reports return 404 even if the clean-up is late, so the promise holds anyway.

**Testing on a phone size found a real bug:** a long link in an offer made the report scroll sideways.

**Likely interview questions**

1. *How do you rate limit by IP behind a proxy?*
   The connection comes from the proxy, so the real address is in a header, but anyone can send headers. We believe one
   configured header, and only if the connection itself comes from the proxy's network. We refuse `X-Forwarded-For`,
   because clients can add to it. If in doubt we use the connecting address, which can only make limits stricter.
2. *What happens if the worker dies in the middle of a check?*
   Workers send a heartbeat every 10 seconds. Every 5 minutes a job looks for work held by a worker that went silent and
   queues it again, at most 3 tries. Checks that lost their job are queued again too, and after an hour they are marked
   failed, so a student is never left waiting forever.
3. *Why hash the IP with a secret key?*
   There are only about 4 billion IPv4 addresses, so a plain hash can be reversed by trying them all. With a secret key
   that is not in the database, a leaked table shows nothing. The rows are also deleted within 2 days.

## M4: Chrome extension

**What was built.** A Chrome extension (Manifest V3, WXT, React). A student selects an offer, right-clicks it and sees
the report in the side panel. "Check this page" reads the visible text of the whole page and shows it first, so the
student can edit it or cancel. The extension has no scoring: it sends text to the same API as the website and shows the
answer. Its types come from the same generated file, so the two can't disagree about the API.

**Why this way.** The extension asks for as little as possible: four permissions and one server address. It can't read
any website until the student clicks. Page text is tied to one tab, one document and one address. If any of them changes,
the preview is removed, so old text is never sent as if it were new. A script opens the finished zip and fails if a
permission was added, and CI runs it.

**Testing in a real browser found a real bug:** the panel went blank after a result was removed. Newer Chrome returns a
promise from `scrollIntoView()`, and a short arrow function passed it to React, which expected a clean-up function. The
unit tests had missed it because the fake returned nothing, so the fake now behaves like Chrome.

**Likely interview questions**

1. *Why not ask for access to all websites?*
   It would be easier, but then the extension could read every page a student opens, including email and banking.
   `activeTab` gives access to one page, only after a click on our icon or menu item. A real-browser test showed that a click
   inside the side panel doesn't count. So the panel asks the student to click the icon, instead of asking for more.
2. *How does the selected text get to the side panel safely?*
   The background script keeps it in memory and hands it over once, only to our own panel, never to a web page. It is
   not put in storage, an address or a log. Chrome can stop the background script when it is idle, and then the text is
   lost. The panel handles that by saying "Select the text again" instead of loading forever.
3. *What if a student checks a second text while the first is still loading?*
   Every check gets its own `AbortController`. Starting a new one cancels the old one, and a cancelled check can't
   update the panel, even if its answer arrives last. A test delays the old answer on purpose to prove it.
