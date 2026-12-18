from datetime import date

from pipeline.quotes import verify_quotes
from schemas.article import Passage
from schemas.check import CheckOutput, Claim, ConflictDetail
from schemas.check import Verdict as CheckVerdict
from schemas.common import ConflictKind

REFUND = "Refunds are available within 14 days of purchase."
FAQ = "You can request a refund up to 30 days after you pay."


def passage(article_id: str, text: str, index: int = 0) -> Passage:
    return Passage(
        passage_id=f"{article_id}#{index}",
        article_id=article_id,
        title=article_id,
        updated=date(2025, 1, 1),
        heading="Heading",
        text=text,
    )


PASSAGES = [
    passage("refunds-policy", f"{REFUND} This covers\nrenewals too."),
    passage("billing-faq", f"Intro.\n\n{FAQ}"),
]


def claim(article_id: str, quote: str) -> Claim:
    return Claim(article_id=article_id, quote=quote, claim="a claim")


def conflict(*claims: Claim) -> CheckOutput:
    return CheckOutput(
        verdict=CheckVerdict.CONFLICT,
        claims=list(claims),
        conflict=ConflictDetail(kind=ConflictKind.NUMERIC, explanation="differs"),
    )


def test_a_conflict_with_real_quotes_from_two_articles_passes() -> None:
    output = conflict(claim("refunds-policy", REFUND), claim("billing-faq", FAQ))
    assert verify_quotes(output, PASSAGES).ok


def test_a_made_up_quote_is_rejected_and_named() -> None:
    made_up = "Refunds are available within 90 days of purchase."
    verdict = verify_quotes(
        conflict(claim("refunds-policy", made_up), claim("billing-faq", FAQ)), PASSAGES
    )
    assert not verdict.ok
    assert made_up in verdict.reason
    assert "word for word" in verdict.reason


def test_a_real_quote_attributed_to_the_wrong_article_is_rejected() -> None:
    verdict = verify_quotes(
        conflict(claim("billing-faq", REFUND), claim("refunds-policy", FAQ)), PASSAGES
    )
    assert not verdict.ok
    assert REFUND in verdict.reason
    assert "billing-faq" in verdict.reason
    assert "refunds-policy" in verdict.reason


def test_a_quote_differing_only_in_whitespace_passes() -> None:
    spaced = "Refunds are available   within 14 days\nof purchase.  This covers renewals too."
    output = conflict(claim("refunds-policy", spaced), claim("billing-faq", FAQ))
    assert verify_quotes(output, PASSAGES).ok


def test_a_quote_differing_in_case_or_punctuation_is_rejected() -> None:
    for altered in (REFUND.lower(), REFUND.rstrip(".")[:-1] + "!", REFUND.replace(",", ";")):
        if altered == REFUND:
            continue
        output = conflict(claim("refunds-policy", altered), claim("billing-faq", FAQ))
        assert not verify_quotes(output, PASSAGES).ok, altered


def test_a_conflict_with_both_quotes_from_one_article_is_rejected() -> None:
    output = conflict(
        claim("refunds-policy", REFUND), claim("refunds-policy", "This covers renewals too.")
    )
    verdict = verify_quotes(output, PASSAGES)
    assert not verdict.ok
    assert "two different articles" in verdict.reason


def test_a_conflict_with_a_single_claim_is_rejected() -> None:
    assert not verify_quotes(conflict(claim("refunds-policy", REFUND)), PASSAGES).ok


def test_a_quote_from_a_passage_that_was_not_retrieved_is_rejected() -> None:
    output = conflict(claim("refunds-policy", REFUND), claim("billing-faq", FAQ))
    assert not verify_quotes(output, PASSAGES[:1]).ok


def test_consistent_with_a_valid_claim_passes() -> None:
    output = CheckOutput(verdict=CheckVerdict.CONSISTENT, claims=[claim("billing-faq", FAQ)])
    assert verify_quotes(output, PASSAGES).ok


def test_consistent_with_a_made_up_claim_is_rejected() -> None:
    output = CheckOutput(verdict=CheckVerdict.CONSISTENT, claims=[claim("billing-faq", "Nope.")])
    assert not verify_quotes(output, PASSAGES).ok


def test_no_coverage_with_no_claims_passes() -> None:
    assert verify_quotes(CheckOutput(verdict=CheckVerdict.NO_COVERAGE, claims=[]), PASSAGES).ok
