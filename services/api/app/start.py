"""Container entry point: `python -m app.start`. Optionally migrates, then serves the API."""

import os
import subprocess
import sys

import uvicorn

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    if settings.migrate_on_start:
        # A failed migration stops the start, so the previous version keeps serving.
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "heads"], check=True)  # noqa: S603
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",  # noqa: S104 (inside a container)
        port=int(os.environ.get("PORT", "8000")),
        # We read the visitor's IP ourselves; uvicorn must not rewrite it from headers.
        proxy_headers=False,
        # The access log would record visitors' IPs next to private report addresses.
        access_log=False,
        server_header=False,
        timeout_graceful_shutdown=15,
    )


if __name__ == "__main__":
    main()
