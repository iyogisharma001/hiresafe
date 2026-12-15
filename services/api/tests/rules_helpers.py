from app.analysis import analyze
from app.extraction.entities import find_entities
from app.extraction.masking import mask_text
from app.llm.fake import FakeLLM
from app.report.models import Report
from app.rules.config import load_ruleset
from app.rules.engine import run_rules


def fired(text: str) -> set[str]:
    """Rules that fire on the text after masking, without the LLM."""
    masked = mask_text(text).text
    return {h.rule_id for h in run_rules(masked, find_entities(masked), None, load_ruleset())}


def report_for(text: str) -> Report:
    return analyze(mask_text(text).text, FakeLLM()).report
