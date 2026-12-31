# HireSafe

HireSafe helps Indian students check whether a job or internship offer shows common scam warning signs.
Paste a message and get a risk level, the lines that caused concern, what was
checked, and what to do next.

> Status: **live** at https://web-production-e2b94059.up.railway.app (current state: [/status](https://web-production-e2b94059.up.railway.app/status)).
> Paste text and get a report made by 12 fixed rules, or check text from a page with the Chrome extension
> in `apps/extension`. An AI reading step is built but switched off until it has been tested on real offers
> (`docs/DECISIONS.md`, decision 42). File uploads and company website checks are not built yet.

## Run it (Windows, PowerShell)

Needs Docker Desktop.

```powershell
docker compose up --build -d
docker compose ps
```

- Website: http://localhost:3000
- API health: http://localhost:8000/health and http://localhost:8000/ready
- API docs: http://localhost:8000/docs

Stop with `docker compose down`.

## Develop and test

Needs Python 3.12 and Node.js 24.15 or later.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
docker compose up -d db
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

With the full stack running, send one offer through the worker:

```powershell
py -3.12 scripts\smoke_check.py
```

Test the production images on a 360 px phone, with backup and restore (first run
`npx playwright install chromium` in `apps/web`):

```powershell
py -3.12 scripts\e2e.py
```

Evaluation (rules only, synthetic data): see `evals/README.md` and `evals/results/latest.md`.

## Layout

| Path | What it is |
|---|---|
| `apps/web` | Next.js website |
| `apps/extension` | Chrome extension (WXT, React) |
| `services/api` | FastAPI API, Procrastinate worker, Alembic migrations |
| `evals` | Evaluation dataset and runner (from M1) |
| `docs` | Spec, decisions, learning notes |
