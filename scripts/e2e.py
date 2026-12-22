"""Test the production images end to end, then remove everything it started.

Needs Docker, Node and `npx playwright install chromium` (once, in apps/web).
Usage: py -3.12 scripts/e2e.py [--keep]
Uses its own Compose project and an empty database, so it never touches your other containers.
"""

import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "hiresafe-e2e"
COMPOSE = ["docker", "compose", "-p", PROJECT, "-f", "docker-compose.prod.yml"]
PASSWORD = secrets.token_hex(24)
ENV = {
    **os.environ,
    "PROD_POSTGRES_PASSWORD": PASSWORD,
    "PROD_RATE_LIMIT_SECRET": secrets.token_hex(32),
    "PROD_WEB_URL": "http://localhost:3100",
    "PROD_API_URL": "http://localhost:8100",
    "BACKUP_DATABASE_URL": f"postgresql://hiresafe:{PASSWORD}@db:5432/hiresafe",
}
# Dropped into both build folders to prove that data files can't enter an image.
MARKERS = [ROOT / "services/api/app/e2e-marker.jsonl", ROOT / "apps/web/public/e2e-marker.jsonl"]


def run(*command: str, cwd: Path = ROOT) -> None:
    started = time.monotonic()
    print(f"\n==> {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=cwd, env=ENV, check=True)
    print(f"    ({time.monotonic() - started:.0f}s)", flush=True)


def sql(statement: str) -> str:
    return subprocess.run(
        [*COMPOSE, "exec", "-T", "db", "psql", "-U", "hiresafe", "-Atc", statement],
        cwd=ROOT, env=ENV, check=True, capture_output=True, text=True,
    ).stdout.strip()


def test_backup_and_restore() -> None:
    """Back up, damage the database, restore, and compare."""
    script = [sys.executable, "scripts/db_backup.py", "--network", f"{PROJECT}_default"]
    # The number of checks and a fingerprint of everything in them.
    count = "SELECT count(*) || ' ' || md5(string_agg(c::text, ',' ORDER BY id)) FROM checks c"
    before = sql(count)
    if not before or before.startswith("0 "):
        raise SystemExit("There must be checks to back up.")
    existing = set((ROOT / "backups").glob("*.dump"))
    run(*script, "backup")
    (dump,) = set((ROOT / "backups").glob("*.dump")) - existing
    try:
        run(*COMPOSE, "stop", "api")
        sql("DELETE FROM checks; DROP TABLE llm_spend")
        run(*script, "restore", str(dump), "--yes-replace-everything")
        run(*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "120", "api")
        if sql(count) != before:
            raise SystemExit("The restored database differs from the backup.")
    finally:
        dump.unlink()
    print(f"BACKUP AND RESTORE PASSED ({before.split()[0]} checks identical)")


def main() -> None:
    npx = shutil.which("npx")
    if not npx:
        raise SystemExit("npx not found")
    try:
        for marker in MARKERS:
            marker.write_text('{"text": "e2e marker"}\n')
        run(*COMPOSE, "build")
        run(sys.executable, "scripts/check_images.py", "hiresafe-api:prod", "hiresafe-web:prod")
        run(*COMPOSE, "up", "-d", "--wait", "--wait-timeout", "180")
        run(npx, "playwright", "test", cwd=ROOT / "apps/web")
        run(sys.executable, "scripts/check_deploy.py", ENV["PROD_WEB_URL"], ENV["PROD_API_URL"])
        test_backup_and_restore()
        run("docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}")
        print("\nE2E PASSED")
    except subprocess.CalledProcessError as error:
        subprocess.run([*COMPOSE, "logs", "--tail", "60"], cwd=ROOT, env=ENV)
        raise SystemExit(f"E2E FAILED: exit code {error.returncode}") from None
    finally:
        for marker in MARKERS:
            marker.unlink(missing_ok=True)
        if "--keep" not in sys.argv:
            # Removes only this project's containers and its own empty database.
            subprocess.run([*COMPOSE, "down", "-v"], cwd=ROOT, env=ENV, capture_output=True)


if __name__ == "__main__":
    main()
