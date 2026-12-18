"""Graders: pure functions `(case, result) -> GradeResult`.

`case.expected` and `result` are plain JSON. A missing or null field makes a grader fail with a
reason; it never raises.
"""

import functools
from collections.abc import Callable

from pydantic import JsonValue

from evalkit.jsonutil import JsonObject
from evalkit.models import Case, GradeResult

Grader = Callable[[Case, JsonObject], GradeResult]
Verdict = tuple[bool, str]


class GradeFailure(Exception):
    """Raised by field helpers when the input cannot be graded; becomes a failing grade."""


def grader(check: Callable[[Case, JsonObject], Verdict]) -> Grader:
    """Turn a check returning (passed, reason) into a grader named after the function."""

    @functools.wraps(check)
    def graded(case: Case, result: JsonObject) -> GradeResult:
        try:
            passed, reason = check(case, result)
        except GradeFailure as failure:
            passed, reason = False, str(failure)
        return GradeResult(grader=check.__name__, passed=passed, reason=reason)

    return graded


def normalise_whitespace(text: str) -> str:
    return " ".join(text.split())


def expected_field(case: Case, key: str) -> JsonValue:
    expected = case.expected
    value = expected.get(key) if isinstance(expected, dict) else None
    if value is None:
        raise GradeFailure(f"case.expected.{key} is missing")
    return value


def result_field(result: JsonObject, key: str) -> JsonValue:
    value = result.get(key)
    if value is None:
        raise GradeFailure(f"result.{key} is missing or null")
    return value


def as_strings(value: JsonValue, description: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise GradeFailure(f"{description} is not a list of strings")
    return [item for item in value if isinstance(item, str)]


def as_objects(value: JsonValue, description: str) -> list[JsonObject]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise GradeFailure(f"{description} is not a list of objects")
    return [item for item in value if isinstance(item, dict)]


def as_text(value: JsonValue, description: str) -> str:
    if not isinstance(value, str):
        raise GradeFailure(f"{description} is not a string")
    return value


def _expected_articles(case: Case) -> list[str]:
    return as_strings(expected_field(case, "expected_articles"), "case.expected.expected_articles")


def _retrieved_article_ids(result: JsonObject) -> set[str]:
    passages = as_objects(result_field(result, "retrieved"), "result.retrieved")
    return {as_text(passage.get("article_id"), "retrieved article_id") for passage in passages}


@grader
def action_match(case: Case, result: JsonObject) -> Verdict:
    expected = as_text(expected_field(case, "expected_action"), "expected_action")
    actual = as_text(result_field(result, "action"), "result.action")
    return actual == expected, f"expected action {expected!r}, got {actual!r}"


@grader
def conflict_pair_match(case: Case, result: JsonObject) -> Verdict:
    expected = set(_expected_articles(case))
    if len(expected) != 2:
        raise GradeFailure("case.expected.expected_articles must name two distinct articles")
    pair = result_field(result, "flagged_pair")
    if not isinstance(pair, dict):
        raise GradeFailure("result.flagged_pair is not an object")
    flagged = {
        as_text(pair.get("article_a"), "flagged_pair.article_a"),
        as_text(pair.get("article_b"), "flagged_pair.article_b"),
    }
    return flagged == expected, f"expected pair {sorted(expected)}, flagged {sorted(flagged)}"


@grader
def retrieved_both_sides(case: Case, result: JsonObject) -> Verdict:
    expected = set(_expected_articles(case))
    missing = expected - _retrieved_article_ids(result)
    if missing:
        return False, f"expected articles not retrieved: {sorted(missing)}"
    return True, "both sides retrieved"


@grader
def must_include(case: Case, result: JsonObject) -> Verdict:
    required = as_strings(expected_field(case, "must_include"), "case.expected.must_include")
    reply = normalise_whitespace(as_text(result_field(result, "reply"), "result.reply")).lower()
    missing = [item for item in required if normalise_whitespace(item).lower() not in reply]
    if missing:
        return False, f"reply is missing required strings: {missing}"
    return True, "reply includes every required string"


@grader
def citation_expected(case: Case, result: JsonObject) -> Verdict:
    expected = set(_expected_articles(case))
    citations = set(as_strings(result_field(result, "citations"), "result.citations"))
    if citations & expected:
        return True, "cites an expected article"
    return False, f"cited {sorted(citations)}, expected one of {sorted(expected)}"


@grader
def quotes_verbatim(case: Case, result: JsonObject) -> Verdict:
    check = result.get("check")
    if not isinstance(check, dict) or not check.get("claims"):
        return True, "vacuous pass: no check or no claims to verify"
    passages = as_objects(result_field(result, "retrieved"), "result.retrieved")
    unverified = [
        quote
        for article_id, quote in _claim_quotes(check)
        if not _quote_in_article(quote, article_id, passages)
    ]
    if unverified:
        return False, f"quotes not found word for word in retrieved passages: {unverified}"
    return True, "every quote appears verbatim"


def _claim_quotes(check: JsonObject) -> list[tuple[str, str]]:
    claims = as_objects(check.get("claims"), "check.claims")
    return [
        (as_text(claim.get("article_id"), "claim.article_id"), as_text(claim.get("quote"), "quote"))
        for claim in claims
    ]


def _quote_in_article(quote: str, article_id: str, passages: list[JsonObject]) -> bool:
    wanted = normalise_whitespace(quote)
    return any(
        wanted in normalise_whitespace(as_text(passage.get("text"), "passage.text"))
        for passage in passages
        if passage.get("article_id") == article_id
    )


@grader
def category_match(case: Case, result: JsonObject) -> Verdict:
    expected = as_text(expected_field(case, "category"), "case.expected.category")
    actual = as_text(result_field(result, "category"), "result.category")
    return actual == expected, f"expected category {expected!r}, got {actual!r}"
