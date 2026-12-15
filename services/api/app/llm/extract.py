"""Ask the LLM for claims, validate them, retry once, then verify every quote."""

import json
import re
from dataclasses import dataclass

from pydantic import ValidationError

from app.extraction.evidence import verify_evidence
from app.llm.base import LLMClient
from app.llm.prompts import EXTRACTION_SYSTEM_PROMPT, build_extraction_prompt
from app.llm.schemas import Extraction

MAX_ATTEMPTS = 2
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")


@dataclass(frozen=True)
class ExtractionOutcome:
    # None when the model never returned valid output; the report is then rules only.
    extraction: Extraction | None
    attempts: int
    dropped_claims: int
    cost_inr: float

    @property
    def partial(self) -> bool:
        return self.extraction is None


def _parse(text: str) -> Extraction:
    return Extraction.model_validate(json.loads(_CODE_FENCE.sub("", text.strip())))


def extract_claims(client: LLMClient, masked_text: str) -> ExtractionOutcome:
    prompt = build_extraction_prompt(masked_text)
    cost = 0.0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        result = client.complete(EXTRACTION_SYSTEM_PROMPT, prompt)
        cost += result.cost_inr
        try:
            extraction = _parse(result.text)
        except (ValueError, ValidationError):
            continue
        verified, dropped = verify_evidence(extraction, masked_text)
        return ExtractionOutcome(verified, attempt, dropped, cost)
    return ExtractionOutcome(None, MAX_ATTEMPTS, 0, cost)
