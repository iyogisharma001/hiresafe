"""Students never see fake-LLM findings: with LLM_PROVIDER=fake the worker runs rules only.

The fake stays available for tests and evaluations.
"""

import uuid

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.analysis import analyze
from app.core.config import Settings
from app.extraction.masking import mask_text
from app.jobs.process import process_check
from app.llm.factory import student_facing_llm

COVER = "The training is completely free; you only need to cover Rs 1,200 for the course material."


def test_fake_provider_gives_students_no_llm() -> None:
    assert student_facing_llm(Settings()) is None
    assert student_facing_llm(Settings(llm_provider="fake")) is None


def test_real_provider_is_used_when_switched_on() -> None:
    settings = Settings(llm_provider="anthropic", anthropic_api_key=SecretStr("sk-ant-test-x"))
    client = student_facing_llm(settings)
    assert client is not None
    assert client.name == "anthropic"


def test_rules_only_report_has_no_ai_findings_and_is_not_partial() -> None:
    report = analyze(mask_text(COVER).text, None).report
    assert report.analysis_mode == "rules_only"
    assert not report.partial
    assert report.partial_reason is None
    assert "POSSIBLE_PAYMENT" not in {r.rule_id for r in report.reasons}
    assert report.extracted.company is None
    assert all(n.rule_id is not None for n in report.could_not_verify)


def test_worker_path_produces_a_rules_only_report(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    created = client.post("/v1/checks", json={"text": COVER})
    check_id = uuid.UUID(created.json()["id"])
    assert process_check(check_id, session_factory, None) == "complete"
    report = client.get(f"/v1/checks/{check_id}").json()["report"]
    assert report["analysis_mode"] == "rules_only"
    assert report["reasons"] == []
