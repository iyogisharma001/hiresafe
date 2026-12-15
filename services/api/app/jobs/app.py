"""Procrastinate app. The worker runs: procrastinate --app=app.jobs.app.app worker"""

import procrastinate

from app.core.config import get_settings

app = procrastinate.App(
    connector=procrastinate.PsycopgConnector(conninfo=get_settings().libpq_database_url),
    import_paths=["app.jobs.tasks"],
)
