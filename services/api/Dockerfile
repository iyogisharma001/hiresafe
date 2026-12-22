# One image for the API, the worker and the migration step.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PYTHONPATH=/app

WORKDIR /app
COPY requirements.lock ./
RUN pip install -r requirements.lock

RUN useradd --create-home --uid 10001 app
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app alembic ./alembic
COPY --chown=app:app app ./app
USER app

EXPOSE 8000
# Uses PORT if the host sets it. MIGRATE_ON_START and RUN_WORKER_IN_API are explained in
# .env.example.
CMD ["python", "-m", "app.start"]
