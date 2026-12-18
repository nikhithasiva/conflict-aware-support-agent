"""The quote verifier: code checks, after the model call, that every quote is real."""

from collections.abc import Sequence

from harness import StepContext, Verdict
from pipeline.inputs import TicketInput
from pipeline.retrieve import RETRIEVE_STEP
from schemas.article import Passage
from schemas.check import CheckOutput
from schemas.check import Verdict as CheckVerdict


def normalise_whitespace(text: str) -> str:
    return " ".join(text.split())


def verify_quotes(output: CheckOutput, passages: Sequence[Passage]) -> Verdict:
    """Pass when every claim's quote appears word for word in a retrieved passage of the claim's
    own article, and a `conflict` verdict rests on claims from at least two articles.

    Only whitespace is normalised; case and punctuation must match exactly. The failure reason
    names the offending quote, so it can be shown to the model on the retry.
    """
    for claim in output.claims:
        problem = _quote_problem(claim.quote, claim.article_id, passages)
        if problem is not None:
            return Verdict.failed(problem)
    if output.verdict is CheckVerdict.CONFLICT:
        article_ids = {claim.article_id for claim in output.claims}
        if len(article_ids) < 2:
            return Verdict.failed(
                "a conflict needs quotes from at least two different articles, "
                f"but all claims are from {sorted(article_ids)}"
            )
    return Verdict.passed()


def quotes_validator(output: CheckOutput, context: StepContext[TicketInput]) -> Verdict:
    """`verify_quotes` as a step validator, reading the passages from the retrieve step."""
    retrieved = context.output(RETRIEVE_STEP, list)
    return verify_quotes(output, [passage for passage in retrieved if isinstance(passage, Passage)])


def _quote_problem(quote: str, article_id: str, passages: Sequence[Passage]) -> str | None:
    wanted = normalise_whitespace(quote)
    holders = {passage.article_id for passage in passages if _contains(passage, wanted)}
    if article_id in holders:
        return None
    if holders:
        return (
            f"quote {quote!r} is attributed to {article_id} but appears only in {sorted(holders)}"
        )
    return f"quote {quote!r} does not appear word for word in any retrieved passage"


def _contains(passage: Passage, normalised_quote: str) -> bool:
    return normalised_quote in normalise_whitespace(passage.text)
