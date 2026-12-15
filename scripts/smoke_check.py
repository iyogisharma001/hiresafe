r"""Send one fictional offer through the running stack and check the worker's report.

Needs only the Python standard library. Works in CI (Linux) and on Windows:
    py -3.12 scripts\smoke_check.py            (from the repo root)
Exits with code 1 and a clear message on any failure.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("HIRESAFE_API", "http://localhost:8000")
OFFER = (
    "Congratulations! You are selected for Data Entry at MegaMart India without interview. "
    "Pay Rs 2,999 registration fee for your laptop. Reply within 2 hours. Contact "
    "megamart.hr.jobs@gmail.com, WhatsApp only."
)
TIMEOUT_SECONDS = 60


def call(method: str, path: str, body: dict[str, str] | None = None, headers: dict[str, str] | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        raw = err.read()
        return err.code, json.loads(raw) if raw else {}


def fail(message: str) -> None:
    print(f"SMOKE CHECK FAILED: {message}")
    sys.exit(1)


def main() -> None:
    status, created = call("POST", "/v1/checks", {"text": OFFER})
    if status != 202:
        fail(f"POST /v1/checks returned {status}: {created}")
    check_id, token = created["id"], created["deletion_token"]
    print(f"Created check {check_id}, status {created['status']}")

    started = time.monotonic()
    # The API only queues; any later status was set by the worker.
    seen: list[str] = [created["status"]]
    while True:
        status, check = call("GET", f"/v1/checks/{check_id}")
        if status != 200:
            fail(f"GET returned {status}: {check}")
        if not seen or seen[-1] != check["status"]:
            seen.append(check["status"])
        if check["status"] in ("complete", "partial", "failed"):
            break
        if time.monotonic() - started > TIMEOUT_SECONDS:
            fail(f"worker did not finish within {TIMEOUT_SECONDS}s (statuses seen: {seen})")
        time.sleep(1)

    print(f"Statuses seen: {' -> '.join(seen)} after {time.monotonic() - started:.1f}s")
    if check["status"] != "complete":
        fail(f"expected status complete, got {check['status']}")
    report = check["report"]
    rules = sorted(r["rule_id"] for r in report["reasons"])
    print(f"Level: {report['level']}; points: {report['points']}; rules: {', '.join(rules)}")
    print(f"Summary: {report['summary']}")
    if report["level"] != "high":
        fail(f"expected level high, got {report['level']}")
    if "PAY_BEFORE_JOIN" not in rules:
        fail("PAY_BEFORE_JOIN did not fire")
    if "megamart.hr.jobs@" in json.dumps(check):
        fail("unmasked email found in the stored report")

    status, _ = call("DELETE", f"/v1/checks/{check_id}", headers={"X-Deletion-Token": token})
    if status != 204:
        fail(f"DELETE returned {status}")
    status, _ = call("GET", f"/v1/checks/{check_id}")
    if status != 404:
        fail(f"check still readable after delete (status {status})")
    print("Deleted the check; GET now returns 404.")
    print("SMOKE CHECK PASSED")


if __name__ == "__main__":
    main()
