"""Step 4: the verdict picks the action. Only a consistent verdict makes a second model call;
holding replies and internal notes for escalations are built by code, never by the model."""

from collections.abc import Iterable, Sequence

from harness import Step, StepContext
from pipeline.chat import StepChat
from pipeline.check import CHECK_STEP, retrieved_passages
from pipeline.inputs import TicketInput
from pipeline.prompting import format_passages, load_prompt
from schemas.article import Passage
from schemas.check import CheckOutput, Claim
from schemas.check import Verdict as CheckVerdict
from schemas.common import Action, ArticleId, ContractModel, NonEmptyStr
from schemas.conflict import FlaggedPair

ACT_STEP = "act"

HOLDING_REPLY = (
    "Thanks for reaching out. I want to make sure you get the right answer, so I’ve passed this "
    "to a teammate who will reply shortly."
)


class ReplyDraft(ContractModel):
    reply: NonEmptyStr


class Resolution(ContractModel):
    """What the act step decided; `finish` copies it into the pipeline result."""

    action: Action
    reply: NonEmptyStr
    citations: list[ArticleId]
    internal_note: NonEmptyStr | None
    flagged_pair: FlaggedPair | None


def act_step(chat: StepChat) -> Step[TicketInput, Resolution]:
    def run(context: StepContext[TicketInput]) -> Resolution:
        check = context.output(CHECK_STEP, CheckOutput)
        passages = retrieved_passages(context)
        if check.verdict is CheckVerdict.CONSISTENT:
            return answer_resolution(chat, context, check, passages)
        if check.verdict is CheckVerdict.CONFLICT:
            return conflict_resolution(check, passages)
        return no_coverage_resolution()

    return Step(ACT_STEP, run)


def answer_resolution(
    chat: StepChat, context: StepContext[TicketInput], check: CheckOutput, passages: list[Passage]
) -> Resolution:
    draft = chat.ask(
        context, load_prompt("reply_system"), reply_message(context.input.text, check, passages),
        ReplyDraft,
    )  # fmt: skip
    return Resolution(
        action=Action.ANSWER,
        reply=draft.reply,
        citations=_unique(claim.article_id for claim in check.claims),
        internal_note=None,
        flagged_pair=None,
    )


def reply_message(ticket_text: str, check: CheckOutput, passages: Sequence[Passage]) -> str:
    quotes = "\n".join(_quoted_claim(claim, passages) for claim in check.claims)
    return (
        f"CUSTOMER TICKET:\n{ticket_text}\n\n"
        f"LINES THE ANSWER RESTS ON:\n{quotes}\n\n"
        f"PASSAGES:\n\n{format_passages(passages)}"
    )


def conflict_resolution(check: CheckOutput, passages: Sequence[Passage]) -> Resolution:
    detail = check.conflict
    if detail is None:
        raise ValueError("a conflict verdict must carry conflict detail")
    first, second, *_ = _unique(claim.article_id for claim in check.claims)
    lines = [
        f"Conflict ({detail.kind.value}): {detail.explanation}",
        *(_quoted_claim(claim, passages) for claim in check.claims),
    ]
    if detail.likely_stale is not None:
        lines.append(
            f"Suggestion only: {detail.likely_stale} looks stale "
            f"({_article_label(detail.likely_stale, passages)})."
        )
    return Resolution(
        action=Action.ESCALATE_CONFLICT,
        reply=HOLDING_REPLY,
        citations=[],
        internal_note="\n".join(lines),
        flagged_pair=FlaggedPair.of(first, second),
    )


def no_coverage_resolution() -> Resolution:
    return _escalation(Action.ESCALATE_NO_COVERAGE, "No help-centre article covers this question.")


def failed_resolution(step: str, reason: str) -> Resolution:
    """For a run that ended early: the customer still gets the holding reply."""
    return _escalation(Action.ESCALATE_CHECK_FAILED, f"The run stopped at step {step}: {reason}")


def _escalation(action: Action, note: str) -> Resolution:
    return Resolution(
        action=action,
        reply=HOLDING_REPLY,
        citations=[],
        internal_note=note,
        flagged_pair=None,
    )


def _quoted_claim(claim: Claim, passages: Sequence[Passage]) -> str:
    label = _article_label(claim.article_id, passages)
    return f'- {claim.article_id} ({label}): "{claim.quote}" [{claim.claim}]'


def _article_label(article_id: str, passages: Sequence[Passage]) -> str:
    for passage in passages:
        if passage.article_id == article_id:
            return f"{passage.title}, updated {passage.updated.isoformat()}"
    return "not among the retrieved passages"


def _unique(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))
