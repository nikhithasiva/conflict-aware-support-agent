import json
from typing import Any

import pytest
from pydantic import ValidationError

from schemas.check import CheckOutput, Verdict

SPEC_EXAMPLE = """
{
  "verdict": "conflict",
  "claims": [
    {"article_id": "refunds-policy",
     "quote": "Refunds are available within 14 days of purchase.",
     "claim": "Refund window is 14 days"},
    {"article_id": "billing-faq",
     "quote": "You can request a refund up to 30 days after you pay.",
     "claim": "Refund window is 30 days"}
  ],
  "conflict": {
    "kind": "numeric",
    "explanation": "The articles give different refund windows with no condition.",
    "likely_stale": "billing-faq"
  }
}
"""

CONFLICT_DETAIL = {"kind": "numeric", "explanation": "Different windows.", "likely_stale": None}
CLAIM = {"article_id": "billing-faq", "quote": "Pay within 30 days.", "claim": "30 days"}


def test_spec_example_validates() -> None:
    output = CheckOutput.model_validate_json(SPEC_EXAMPLE)
    assert output.verdict is Verdict.CONFLICT
    assert output.conflict is not None
    assert output.conflict.likely_stale == "billing-faq"


def test_conflict_verdict_without_conflict_is_rejected() -> None:
    payload = json.loads(SPEC_EXAMPLE)
    del payload["conflict"]
    with pytest.raises(ValidationError, match="conflict is required"):
        CheckOutput.model_validate(payload)


def test_conflict_verdict_with_null_conflict_is_rejected() -> None:
    payload = json.loads(SPEC_EXAMPLE)
    payload["conflict"] = None
    with pytest.raises(ValidationError, match="conflict is required"):
        CheckOutput.model_validate(payload)


@pytest.mark.parametrize("verdict", ["consistent", "no_coverage"])
def test_other_verdict_with_conflict_is_rejected(verdict: str) -> None:
    payload: dict[str, Any] = {"verdict": verdict, "claims": [CLAIM], "conflict": CONFLICT_DETAIL}
    with pytest.raises(ValidationError, match="conflict must be absent"):
        CheckOutput.model_validate(payload)


@pytest.mark.parametrize("verdict", ["consistent", "no_coverage"])
def test_other_verdict_without_conflict_is_accepted(verdict: str) -> None:
    output = CheckOutput.model_validate({"verdict": verdict, "claims": []})
    assert output.conflict is None


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        CheckOutput.model_validate({"verdict": "consistent", "claims": [], "confidence": 0.9})


def test_unknown_verdict_and_kind_are_rejected() -> None:
    with pytest.raises(ValidationError):
        CheckOutput.model_validate({"verdict": "maybe", "claims": []})
    payload = json.loads(SPEC_EXAMPLE)
    payload["conflict"]["kind"] = "typo"
    with pytest.raises(ValidationError):
        CheckOutput.model_validate(payload)
