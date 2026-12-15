"""Background tasks. Real tasks (analysis, retention cleanup) arrive in M1 and M2."""

from app.jobs.app import app


@app.task(name="ping", queue="default")
def ping(message: str) -> str:
    """Smoke-test task used to check that the worker picks up jobs."""
    return f"pong: {message}"
