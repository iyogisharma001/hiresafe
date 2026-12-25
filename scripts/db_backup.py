"""Back up or restore the database with pg_dump and pg_restore, run in a Docker container.

The database address comes from BACKUP_DATABASE_URL, so it never appears in the command line.

  py -3.12 scripts/db_backup.py backup
  py -3.12 scripts/db_backup.py restore backups/hiresafe-20261222-120000.dump --yes-replace-everything

Backups hold masked reports. They go to backups/ (ignored by git), and every backup run deletes
backups older than 6 days, because the privacy page promises that. See docs/DEPLOY.md.
"""

import argparse
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "backups"
KEEP = timedelta(days=6)
STAMP = "hiresafe-%Y%m%d-%H%M%S.dump"


def run(shell_command: str, args: argparse.Namespace, **streams: object) -> None:
    command = ["docker", "run", "--rm", "-i", "-e", "BACKUP_DATABASE_URL"]
    if args.network:
        command += ["--network", args.network]
    command += [args.image, "sh", "-c", shell_command]
    if subprocess.run(command, **streams).returncode != 0:  # type: ignore[call-overload]
        raise SystemExit("FAILED. The message above says why.")


def delete_old(now: datetime) -> None:
    for file in FOLDER.glob("hiresafe-*.dump"):
        try:
            made = datetime.strptime(file.name, STAMP).replace(tzinfo=UTC)
        except ValueError:
            continue  # Not made by this script.
        if made < now - KEEP:
            file.unlink()
            print(f"Deleted old backup {file.name}")


def backup(args: argparse.Namespace) -> None:
    now = datetime.now(UTC)
    FOLDER.mkdir(exist_ok=True)
    target = FOLDER / now.strftime(STAMP)
    partial = target.with_suffix(".partial")
    try:
        with partial.open("wb") as file:
            run('pg_dump "$BACKUP_DATABASE_URL" --format=custom --no-owner', args, stdout=file)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    # Only after a good backup, so a failing one never leaves you with nothing.
    delete_old(now)
    print(f"Backup saved: {target} ({target.stat().st_size:,} bytes)")


def restore(args: argparse.Namespace) -> None:
    if not args.yes_replace_everything:
        raise SystemExit("This replaces the whole database. Add --yes-replace-everything.")
    with Path(args.file).open("rb") as file:
        # One transaction: if anything fails, the database stays as it was.
        run(
            'pg_restore --dbname="$BACKUP_DATABASE_URL" --clean --if-exists --no-owner '
            "--single-transaction --exit-on-error",
            args,
            stdin=file,
        )
    print("Restored. Restart the API so the newest migrations and clean-up run.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])  # type: ignore[union-attr]
    parser.add_argument("--network", help="Docker network of a local database")
    # pg_dump must not be older than the database server.
    parser.add_argument("--image", default="pgvector/pgvector:pg17")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backup")
    restore_parser = commands.add_parser("restore")
    restore_parser.add_argument("file")
    restore_parser.add_argument("--yes-replace-everything", action="store_true")
    args = parser.parse_args()
    if not os.environ.get("BACKUP_DATABASE_URL"):
        raise SystemExit("Set BACKUP_DATABASE_URL first.")
    (backup if args.command == "backup" else restore)(args)


if __name__ == "__main__":
    main()
