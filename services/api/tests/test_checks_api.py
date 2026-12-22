"""The full text-check flow through the API, using the fake LLM and no key."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Check, Feedback
from app.jobs.process import process_check
from app.llm.fake import FakeLLM
from tests.conftest import RecordingQueue

SCAM = (
    "Dear Priya Sharma, you are selected without interview at MegaMart India. Pay Rs 2,999 "
    "registration fee within 2 hours. Call 9876543210 or mail priya.recruiter@gmail.com."
)


def create(client: TestClient, text: str = SCAM) -> dict[str, str]:
    response = client.post("/v1/checks", json={"text": text})
    assert response.status_code == 202, response.text
    body: dict[str, str] = response.json()
    return body


def test_create_check_queues_masked_text_only(
    client: TestClient, queue: RecordingQueue, session_factory: sessionmaker[Session]
) -> None:
    body = create(client)
    assert body["status"] == "queued"
    assert len(body["deletion_token"]) >= 40
    check_id = uuid.UUID(body["id"])
    assert queue.queued == [check_id]
    with session_factory() as session:
        check = session.get(Check, check_id)
        assert check is not None
        assert check.masked_text is not None
        assert "9876543210" not in check.masked_text
        assert "priya.recruiter" not in check.masked_text
        assert "Priya Sharma" not in check.masked_text
        assert "MegaMart India" in check.masked_text
        # Only the hash of the token is stored.
        assert body["deletion_token"] not in check.deletion_token_hash
        assert len(check.deletion_token_hash) == 64


def test_full_flow_queued_then_complete_report(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    body = create(client)
    first = client.get(f"/v1/checks/{body['id']}")
    assert first.json()["status"] == "queued"
    assert first.json()["report"] is None
    assert first.headers["X-Robots-Tag"] == "noindex, nofollow"
    assert first.headers["Cache-Control"] == "no-store"

    assert process_check(uuid.UUID(body["id"]), session_factory, FakeLLM()) == "complete"

    done = client.get(f"/v1/checks/{body['id']}").json()
    assert done["status"] == "complete"
    report = done["report"]
    assert report["level"] == "high"
    assert {"PAY_BEFORE_JOIN", "NO_INTERVIEW", "FREE_EMAIL", "PRESSURE"} <= {
        r["rule_id"] for r in report["reasons"]
    }
    assert report["ruleset_version"] == "2026.12-campus1"
    assert "9876543210" not in str(done)


def test_job_is_idempotent(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    check_id = uuid.UUID(create(client)["id"])
    assert process_check(check_id, session_factory, FakeLLM()) == "complete"
    report_before = client.get(f"/v1/checks/{check_id}").json()["report"]
    assert process_check(check_id, session_factory, FakeLLM()) == "already_finished"
    assert client.get(f"/v1/checks/{check_id}").json()["report"] == report_before


def test_llm_failure_gives_partial_status(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    check_id = uuid.UUID(create(client)["id"])
    assert process_check(check_id, session_factory, FakeLLM("invalid_json")) == "partial"
    body = client.get(f"/v1/checks/{check_id}").json()
    assert body["status"] == "partial"
    assert body["report"]["analysis_mode"] == "rules_only"
    assert body["report"]["level"] == "high"


def test_job_for_deleted_check_does_nothing(session_factory: sessionmaker[Session]) -> None:
    assert process_check(uuid.uuid4(), session_factory, FakeLLM()) == "missing"


def test_unexpected_analysis_error_marks_check_failed(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    class BrokenLLM:
        name = "broken"
        requires_guard = False

        def complete(self, system: str, user: str) -> object:
            raise RuntimeError("provider down")

        def max_cost_usd(self, system: str, user: str) -> float:
            return 0.0

    check_id = uuid.UUID(create(client)["id"])
    assert process_check(check_id, session_factory, BrokenLLM()) == "failed"  # type: ignore[arg-type]
    body = client.get(f"/v1/checks/{check_id}").json()
    assert (body["status"], body["error_code"], body["report"]) == (
        "failed",
        "analysis_failed",
        None,
    )


def test_rejects_too_short_and_too_long_text(client: TestClient, queue: RecordingQueue) -> None:
    short = client.post("/v1/checks", json={"text": "   hi   "})
    assert short.status_code == 422
    assert short.json()["error"]["code"] == "text_too_short"
    long = client.post("/v1/checks", json={"text": "a" * 20_001})
    assert long.json()["error"]["code"] == "text_too_long"
    missing = client.post("/v1/checks", json={})
    assert missing.json()["error"]["code"] == "invalid_request"
    assert queue.queued == []


def test_unknown_check_is_404(client: TestClient) -> None:
    response = client.get(f"/v1/checks/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert client.get("/v1/checks/not-a-uuid").status_code == 422


def test_delete_needs_the_right_token(client: TestClient) -> None:
    body = create(client)
    url = f"/v1/checks/{body['id']}"
    assert client.delete(url).status_code == 422
    wrong = client.delete(url, headers={"X-Deletion-Token": "wrong"})
    assert wrong.status_code == 403
    assert wrong.json()["error"]["code"] == "invalid_token"
    assert client.get(url).status_code == 200
    ok = client.delete(url, headers={"X-Deletion-Token": body["deletion_token"]})
    assert ok.status_code == 204
    assert client.get(url).status_code == 404


def test_feedback_is_saved_masked_and_deleted_with_the_check(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    body = create(client)
    url = f"/v1/checks/{body['id']}/feedback"
    saved = client.post(url, json={"verdict": "wrong", "comment": "Call me on 9876543210"})
    assert saved.status_code == 201
    assert client.post(url, json={"verdict": "maybe"}).status_code == 422
    with session_factory() as session:
        [row] = session.scalars(
            select(Feedback).where(Feedback.check_id == uuid.UUID(body["id"]))
        ).all()
        assert row.comment == "Call me on [phone]"
    client.delete(f"/v1/checks/{body['id']}", headers={"X-Deletion-Token": body["deletion_token"]})
    with session_factory() as session:
        assert (
            session.scalars(
                select(Feedback).where(Feedback.check_id == uuid.UUID(body["id"]))
            ).all()
            == []
        )


def test_feedback_for_unknown_check_is_404(client: TestClient) -> None:
    response = client.post(f"/v1/checks/{uuid.uuid4()}/feedback", json={"verdict": "correct"})
    assert response.status_code == 404


def test_secure_headers_are_set(client: TestClient) -> None:
    response = client.get("/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
