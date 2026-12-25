"""Rate limits per client IP and for the whole site, and which IP is believed."""

import re
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core import client_ip as client_ip_module
from app.core.client_ip import client_ip, rate_limit_subject
from app.core.config import Settings, get_settings
from app.core.rate_limit import Limit, check_limits, format_retry_time
from app.db.session import get_session
from app.main import create_app
from tests.conftest import RecordingQueue

OFFER = "Following your interview, we are glad to offer you a data analyst internship."
PROXY = "100.64.0.7"
OUTSIDER = "203.0.113.50"

MakeClient = Callable[..., TestClient]


@pytest.fixture
def make_client(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> Iterator[MakeClient]:
    """A client connecting from a chosen address, with chosen settings."""

    def make(peer: str = OUTSIDER, **env: str) -> TestClient:
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        get_settings.cache_clear()

        def override_session() -> Iterator[Session]:
            with session_factory() as session:
                yield session

        app = create_app(job_queue=RecordingQueue())
        app.dependency_overrides[get_session] = override_session
        test_client = TestClient(app, client=(peer, 40000))
        opened.append(test_client)
        return test_client.__enter__()

    opened: list[TestClient] = []
    with session_factory() as session:
        session.execute(text("DELETE FROM rate_limits"))
        session.commit()
    yield make
    for test_client in opened:
        test_client.__exit__(None, None, None)
    monkeypatch.undo()
    get_settings.cache_clear()


def post(client: TestClient, **headers: str) -> int:
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return client.post("/v1/checks", json={"text": OFFER}, headers=names).status_code


# --- Limits ---------------------------------------------------------------------------------


def test_defaults_are_20_an_hour_60_a_day_and_500_for_the_site() -> None:
    settings = Settings(_env_file=None)
    assert settings.rate_limit_checks_per_hour == 20
    assert settings.rate_limit_checks_per_day == 60
    assert settings.rate_limit_site_checks_per_day == 500


def test_blocked_student_sees_when_to_try_again(make_client: MakeClient) -> None:
    client = make_client(RATE_LIMIT_CHECKS_PER_HOUR="2")
    assert [post(client), post(client)] == [202, 202]
    blocked = client.post("/v1/checks", json={"text": OFFER})
    assert blocked.status_code == 429
    error = blocked.json()["error"]
    assert error["code"] == "rate_limited"
    assert re.search(r"try again after \d{1,2}:\d\d (AM|PM) on \d{1,2} \w+", error["message"])
    assert "India time" in error["message"]
    retry_at = datetime.fromisoformat(error["retry_at"])
    assert timedelta(minutes=59) < retry_at - datetime.now(UTC) <= timedelta(minutes=60)
    assert 3500 < int(blocked.headers["Retry-After"]) <= 3600


def test_daily_limit_applies_after_the_hourly_one(make_client: MakeClient) -> None:
    client = make_client(RATE_LIMIT_CHECKS_PER_DAY="1")
    assert post(client) == 202
    blocked = client.post("/v1/checks", json={"text": OFFER})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 23 * 3600


def test_site_limit_stops_everyone_with_its_own_message(make_client: MakeClient) -> None:
    client = make_client(RATE_LIMIT_SITE_CHECKS_PER_DAY="1")
    assert post(client) == 202
    other = make_client("203.0.113.99", RATE_LIMIT_SITE_CHECKS_PER_DAY="1")
    blocked = other.post("/v1/checks", json={"text": OFFER})
    assert blocked.status_code == 429
    assert "everyone" in blocked.json()["error"]["message"]


def test_a_rejected_text_does_not_use_up_a_check(make_client: MakeClient) -> None:
    client = make_client(RATE_LIMIT_CHECKS_PER_HOUR="1")
    assert client.post("/v1/checks", json={"text": "too short"}).status_code == 422
    assert post(client) == 202


def test_two_students_have_separate_limits(make_client: MakeClient) -> None:
    first = make_client("203.0.113.1", RATE_LIMIT_CHECKS_PER_HOUR="1")
    second = make_client("203.0.113.2", RATE_LIMIT_CHECKS_PER_HOUR="1")
    assert [post(first), post(second), post(first)] == [202, 202, 429]


def test_reads_deletes_and_feedback_are_limited_too(make_client: MakeClient) -> None:
    missing = "/v1/checks/00000000-0000-4000-8000-00000000dead"
    client = make_client(
        RATE_LIMIT_READS_PER_MINUTE="1",
        RATE_LIMIT_DELETES_PER_HOUR="1",
        RATE_LIMIT_FEEDBACK_PER_HOUR="1",
    )
    assert [client.get(missing).status_code for _ in range(2)] == [404, 429]
    token = {"X-Deletion-Token": "x"}
    assert [client.delete(missing, headers=token).status_code for _ in range(2)] == [404, 429]
    body = {"verdict": "correct"}
    codes = [client.post(f"{missing}/feedback", json=body).status_code for _ in range(2)]
    assert codes == [404, 429]


def test_browser_may_read_the_retry_header(make_client: MakeClient) -> None:
    client = make_client()
    response = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert "Retry-After" in response.headers["access-control-expose-headers"]


def test_parallel_requests_cannot_pass_the_limit(session_factory: sessionmaker[Session]) -> None:
    limit = Limit("parallel-test", 5, timedelta(hours=1))

    def attempt(_: int) -> bool:
        with session_factory() as session:
            return check_limits(session, "same-subject", [limit]) is None

    with ThreadPoolExecutor(8) as pool:
        allowed = list(pool.map(attempt, range(24)))
    assert allowed.count(True) == 5


def test_a_new_window_starts_after_the_old_one_ends(session_factory: sessionmaker[Session]) -> None:
    limit = Limit("window-test", 1, timedelta(hours=1))
    start = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    with session_factory() as session:
        assert check_limits(session, "s", [limit], now=start) is None
        blocked = check_limits(session, "s", [limit], now=start + timedelta(minutes=59))
        assert blocked is not None
        # Trying while blocked never pushes the time back.
        assert blocked.retry_at == start + timedelta(hours=1)
        assert check_limits(session, "s", [limit], now=start + timedelta(hours=1)) is None


def test_retry_time_is_india_time_and_never_early() -> None:
    # 11:05:01 UTC is 16:35:01 in India, so the shown minute rounds up.
    shown = format_retry_time(datetime(2026, 12, 22, 11, 5, 1, tzinfo=UTC))
    assert shown == "4:36 PM on 22 December (India time)"
    assert format_retry_time(datetime(2026, 12, 22, 19, 0, tzinfo=UTC)).startswith("12:30 AM on 23")


# --- Which address is believed --------------------------------------------------------------

TRUST = {"CLIENT_IP_HEADER": "X-Real-IP", "TRUSTED_PROXY_CIDRS": "100.64.0.0/10"}


def test_spoofed_headers_cannot_bypass_the_limit(make_client: MakeClient) -> None:
    """Someone connecting directly, not through the proxy, changes every header each time."""
    client = make_client(OUTSIDER, RATE_LIMIT_CHECKS_PER_HOUR="1", **TRUST)
    assert post(client, X_Real_IP="198.51.100.1", X_Forwarded_For="198.51.100.1") == 202
    assert post(client, X_Real_IP="198.51.100.2", X_Forwarded_For="198.51.100.2") == 429
    assert post(client, Forwarded="for=198.51.100.3", CF_Connecting_IP="198.51.100.3") == 429


def test_x_forwarded_for_through_the_real_proxy_changes_nothing(make_client: MakeClient) -> None:
    """The proxy sets X-Real-IP; an X-Forwarded-For sent by the student is passed along."""
    client = make_client(PROXY, RATE_LIMIT_CHECKS_PER_HOUR="1", **TRUST)
    assert post(client, X_Real_IP="198.51.100.1", X_Forwarded_For="1.1.1.1") == 202
    assert post(client, X_Real_IP="198.51.100.1", X_Forwarded_For="2.2.2.2") == 429
    assert post(client, X_Real_IP="198.51.100.2", X_Forwarded_For="1.1.1.1") == 202


def test_without_settings_every_header_is_ignored(make_client: MakeClient) -> None:
    client = make_client(PROXY, RATE_LIMIT_CHECKS_PER_HOUR="1")
    assert post(client, X_Real_IP="198.51.100.1") == 202
    assert post(client, X_Real_IP="198.51.100.2") == 429


@pytest.mark.parametrize(
    "values", [[], ["not-an-ip"], ["198.51.100.1, 198.51.100.2"], ["198.51.100.1", "198.51.100.2"]]
)
def test_missing_invalid_or_repeated_header_falls_back_to_the_connection(
    values: list[str],
) -> None:
    settings = Settings(
        _env_file=None, client_ip_header="X-Real-IP", trusted_proxy_cidrs="100.64.0.0/10"
    )
    assert client_ip(PROXY, values, settings) == (PROXY, False)


def test_header_from_the_proxy_is_used() -> None:
    settings = Settings(
        _env_file=None, client_ip_header="X-Real-IP", trusted_proxy_cidrs="100.64.0.0/10,fd12::/16"
    )
    assert client_ip(PROXY, ["198.51.100.1"], settings) == ("198.51.100.1", True)
    assert client_ip("fd12::5", ["198.51.100.1"], settings) == ("198.51.100.1", True)
    assert client_ip("::ffff:100.64.0.7", ["198.51.100.1"], settings) == ("198.51.100.1", True)


@pytest.mark.parametrize("header", ["X-Forwarded-For", "x-forwarded-for", "Forwarded"])
def test_headers_that_clients_can_extend_are_refused(header: str) -> None:
    with pytest.raises(ValueError, match="CLIENT_IP_HEADER"):
        Settings(_env_file=None, client_ip_header=header)


def test_ipv6_addresses_in_one_network_share_a_limit_and_nothing_readable_is_stored(
    make_client: MakeClient, session_factory: sessionmaker[Session]
) -> None:
    settings = Settings(_env_file=None, rate_limit_secret="k" * 40)
    one = rate_limit_subject("2001:db8:1:2::1", settings)
    assert one == rate_limit_subject("2001:db8:1:2:ffff::9", settings)
    assert one != rate_limit_subject("2001:db8:1:3::1", settings)
    assert one != rate_limit_subject("2001:db8:1:2::1", Settings(_env_file=None))
    assert post(make_client(OUTSIDER)) == 202
    with session_factory() as session:
        rows = str(session.execute(text("SELECT * FROM rate_limits")).all())
    assert OUTSIDER not in rows


def test_an_untrusted_proxy_is_named_once_in_the_log_but_a_visitor_never_is(
    make_client: MakeClient, caplog: pytest.LogCaptureFixture
) -> None:
    """The owner needs the proxy's network for TRUSTED_PROXY_CIDRS at the first deployment."""
    client_ip_module.hint_untrusted_proxy.cache_clear()
    trust = {"CLIENT_IP_HEADER": "X-Real-IP", "TRUSTED_PROXY_CIDRS": "192.0.2.0/24"}
    public = "8.8.8.8"  # The test addresses above are not public ones.
    outsider = make_client(public, **trust)
    outsider.get("/v1/status", headers={"X-Real-IP": "198.51.100.1"})
    assert "TRUSTED_PROXY_CIDRS" not in caplog.text
    proxy = make_client(PROXY, **trust)
    for _ in range(3):
        proxy.get("/v1/status", headers={"X-Real-IP": "198.51.100.1"})
    assert caplog.text.count("TRUSTED_PROXY_CIDRS") == 1
    assert PROXY in caplog.text
    assert public not in caplog.text
    assert "198.51.100.1" not in caplog.text
