"""Check a deployed HireSafe from the outside. Sends no offer text.

Usage: py -3.12 scripts/check_deploy.py https://YOUR-WEBSITE https://YOUR-API [--expect-proxy]
The last check uses up your own "delete" limit for one hour, on purpose.
"""

import json
import sys
import urllib.error
import urllib.request

results: list[bool] = []


def fetch(
    url: str, method: str = "GET", headers: dict[str, str] | None = None
) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(url, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()


def check(name: str, passed: bool, detail: object = "") -> None:
    results.append(passed)
    print(f"{'PASS' if passed else 'FAIL'}  {name}{f'  ({detail})' if detail != '' else ''}")


def main() -> None:
    urls = [a.rstrip("/") for a in sys.argv[1:] if not a.startswith("--")]
    if len(urls) != 2:
        raise SystemExit(__doc__)
    web, api = urls

    status, _, body = fetch(f"{api}/v1/status")
    facts = json.loads(body) if status == 200 else {}
    check("database works", facts.get("database") == "ok", facts.get("database", status))
    check("worker is alive", facts.get("worker") == "alive", facts.get("worker", status))
    check("retention ran", facts.get("retention") == "ok", facts.get("last_retention_run", status))
    check("AI is off", facts.get("ai_reading") == "off", facts.get("ai_reading", status))
    status, _, _ = fetch(f"{api}/docs")
    check("API docs are closed", status == 404, status)
    status, headers, _ = fetch(f"{web}/")
    check("website answers", status == 200, status)
    policy = headers.get("content-security-policy", "")
    check("website may talk to this API", f"connect-src 'self' {api};" in policy)
    if web.startswith("https://"):
        check("website asks for HTTPS only", "strict-transport-security" in headers)
    _, headers, _ = fetch(f"{api}/health", headers={"Origin": web})
    check("API accepts this website", headers.get("access-control-allow-origin") == web)

    if "--expect-proxy" in sys.argv:
        _, _, body = fetch(f"{api}/v1/status")
        source = json.loads(body).get("visitor_ip")
        check("visitor IP comes from the hosting proxy", source == "proxy_header", source)
    # A different made-up address in every request. If one were believed, no limit would be reached.
    missing = f"{api}/v1/checks/00000000-0000-4000-8000-000000000000"
    codes: list[int] = []
    for i in range(1, 62):
        fake = f"198.51.100.{i}"
        sent = {"X-Real-IP": fake, "X-Forwarded-For": fake, "Forwarded": f"for={fake}"}
        codes.append(fetch(missing, "DELETE", {**sent, "X-Deletion-Token": "none"})[0])
        if codes[-1] == 429:
            break
    check("fake IP headers don't avoid limits", codes[-1] == 429, f"after {len(codes)} requests")

    print(f"{results.count(True)} of {len(results)} passed")
    if not all(results):
        raise SystemExit("DEPLOY CHECK FAILED")
    print("DEPLOY CHECK PASSED")


if __name__ == "__main__":
    main()
