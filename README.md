# HireSafe

HireSafe helps Indian students check whether a job or internship offer shows common scam warning signs.
Paste a message or upload an offer letter, and get a risk level, the lines that caused concern, what was
checked, and what to do next.

> Status: **M0 scaffold.** The checker itself is not built yet. See `docs/SPEC.md` for the plan.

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

## Layout

| Path | What it is |
|---|---|
| `apps/web` | Next.js website |
| `services/api` | FastAPI API, Procrastinate worker, Alembic migrations |
| `evals` | Evaluation dataset and runner (from M1) |
| `docs` | Spec, decisions, learning notes |
