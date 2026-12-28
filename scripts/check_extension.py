"""Checks the packaged Chrome extension: exact permissions, and nothing in it that shouldn't be.

Usage, after `npm run zip` in apps/extension: py -3.12 scripts/check_extension.py
"""

import json
import sys
import zipfile
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent.parent / "apps" / "extension" / ".output"

# Adding anything here means asking every student for more access. Say why in docs/DECISIONS.md.
PERMISSIONS = {"activeTab", "contextMenus", "scripting", "sidePanel"}
HOSTS = {"https://api-production-af28ec72.up.railway.app/*"}
MANIFEST_KEYS = {
    "manifest_version",
    "name",
    "description",
    "version",
    "icons",
    "minimum_chrome_version",
    "permissions",
    "host_permissions",
    "action",
    "background",
    "side_panel",
}
FILE_TYPES = {".js", ".css", ".html", ".json", ".png"}


def find_problems(package: zipfile.ZipFile) -> list[str]:
    problems = []
    manifest = json.loads(package.read("manifest.json"))
    if set(manifest["permissions"]) != PERMISSIONS:
        problems.append(f"permissions are {sorted(manifest['permissions'])}")
    if set(manifest["host_permissions"]) != HOSTS:
        problems.append(f"host permissions are {manifest['host_permissions']}")
    # Catches content scripts, optional permissions, pages opened to websites and so on.
    if extra := set(manifest) - MANIFEST_KEYS:
        problems.append(f"unexpected manifest keys: {sorted(extra)}")
    if manifest["name"] != "HireSafe":
        problems.append(f"the name is {manifest['name']!r}, so this isn't the production build")
    for name in package.namelist():
        if not name.endswith("/") and Path(name).suffix not in FILE_TYPES:
            problems.append(f"unexpected file: {name}")
        if name.endswith(".html") and b'src="http' in package.read(name):
            problems.append(f"{name} loads a script from the internet")
    return problems


def main() -> int:
    packages = sorted(OUTPUT.glob("*-chrome.zip"))
    if len(packages) != 1:
        print(f"Expected one package in {OUTPUT}, found {len(packages)}. Run: npm run zip")
        return 1
    with zipfile.ZipFile(packages[0]) as package:
        manifest = json.loads(package.read("manifest.json"))
        print(f"{packages[0].name}: {packages[0].stat().st_size / 1024:.0f} KB")
        for name in sorted(package.namelist()):
            print(f"  {name}")
        print("Permissions:", ", ".join(sorted(manifest["permissions"])))
        print("Host permissions:", ", ".join(manifest["host_permissions"]))
        problems = find_problems(package)
    for problem in problems:
        print(f"PROBLEM: {problem}")
    print("Package check failed." if problems else "Package check passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
