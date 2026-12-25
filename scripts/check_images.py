"""Fail if a production image holds evaluation data, tests, backups or secrets.

Usage: py -3.12 scripts/check_images.py hiresafe-api:prod hiresafe-web:prod
Compares every file under the images' /app with every file under evals/, by name and by content.
Reports only the paths inside the image, never what the files contain.
"""

import hashlib
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_PARTS = {"evals", "tests", "e2e", "backups", "private", ".git"}
FORBIDDEN_SUFFIXES = (".jsonl", ".dump", ".test.ts", ".test.tsx")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def problems(image: str, eval_names: set[str], eval_hashes: set[str]) -> tuple[int, list[str]]:
    container = subprocess.run(
        ["docker", "create", image], check=True, capture_output=True, text=True
    ).stdout.strip()
    found: list[str] = []
    count = 0
    try:
        export = subprocess.Popen(["docker", "cp", f"{container}:/app", "-"], stdout=subprocess.PIPE)
        assert export.stdout is not None
        with tarfile.open(fileobj=export.stdout, mode="r|") as archive:
            for member in archive:
                if not member.isfile():
                    continue
                count += 1
                path = Path(member.name)
                # Packages from npm may have their own "tests" folders; those are not ours.
                ours = "node_modules" not in path.parts
                if ours and (
                    FORBIDDEN_PARTS & set(path.parts)
                    or path.name.endswith(FORBIDDEN_SUFFIXES)
                    or path.name.startswith(".env")
                    or path.name in eval_names
                ):
                    found.append(member.name)
                    continue
                data = archive.extractfile(member)
                if data and member.size and digest(data.read()) in eval_hashes:
                    found.append(member.name)
        if export.wait() != 0:
            raise SystemExit(f"Could not read {image}")
    finally:
        subprocess.run(["docker", "rm", container], check=True, capture_output=True)
    return count, found


def main() -> None:
    files = [f for f in (ROOT / "evals").rglob("*") if f.is_file() and f.stat().st_size]
    private = [f for f in files if "private" in f.parts]
    names = {f.name for f in files if f.name.lower() != "readme.md"}
    hashes = {digest(f.read_bytes()) for f in files}
    failed = False
    for image in sys.argv[1:]:
        count, found = problems(image, names, hashes)
        # An empty listing would make this check pass for the wrong reason.
        if count == 0 or found:
            failed = True
        print(f"{image}: {count} files, {len(found)} forbidden")
        for name in found:
            print(f"  FORBIDDEN {name}")
    print(f"Compared with {len(files)} evaluation files, {len(private)} of them private.")
    if failed or len(sys.argv) < 2:
        raise SystemExit("IMAGE CHECK FAILED")
    print("IMAGE CHECK PASSED")


if __name__ == "__main__":
    main()
