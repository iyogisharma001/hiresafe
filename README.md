# HireSafe

HireSafe helps Indian students check whether a job or internship offer shows common scam warning signs.
Paste a message and get a risk level, the lines that caused concern, what was
checked, and what to do next.

> Status: **M3 launch readiness.** Paste text and get a report made by fixed rules, with no AI. Not deployed yet; see
> `docs/DEPLOY.md`. Uploads and website checks arrive in M2.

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
| `services/api` | FastAPI API, Procrastinate worker, Alembic migrations |
| `evals` | Evaluation dataset and runner (from M1) |
| `docs` | Spec, decisions, learning notes |
