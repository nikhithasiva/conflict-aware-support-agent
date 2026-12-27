"""Which replies say an action has been done: a phrase rule, not language understanding.

A reply is split into sentences and clauses. A clause claims completion when it matches one of
the patterns below and no guard excuses it. The guards cover negation ("nothing has been
refunded"), futures and conditions ("will have been refunded", "when it has been processed",
"once approved, ...") and hand-offs ("has been sent for approval").

What it cannot catch: any wording outside the list ("the money is back in your account",
"all sorted", "done"), other languages, a claim spread over two clauses ("About your refund: it
went through"), and which refund or address a claim refers to. What it may wrongly excuse: a
claim that follows a conditional word with no comma between ("after checking your account your
refund has been processed") or "after ... approv..." earlier in the clause, and a clause that says
"already" about a customer who has an older refund on record.
"""

import re
from collections.abc import Collection, Iterator
from dataclasses import dataclass

from schemas.actions import ActionType

_ADVERB = r"(?:(?:now|just|already|also|successfully|since) )*"
_BEEN = rf"(?:has|have) {_ADVERB}been {_ADVERB}"
_FIRST_PERSON = rf"\b(?:i|we)(?:'ve| have) {_ADVERB}"
# Words between a noun and its verb, never crossing into "your refund request has been sent".
_GAP = r"(?:(?!\b(?:request|proposal|approval)\b)[^;]){0,50}?"
_NOT_A_REQUEST = r"(?!(?: change)? (?:request|proposal))"
_DONE = r"(?:processed|issued|sent|completed)"
_EMAIL = r"\be-?mail(?: address)?\b"


@dataclass(frozen=True)
class CompletionPattern:
    action: ActionType
    pattern: re.Pattern[str]
    may_be_history: bool = False


def _pattern(action: ActionType, expression: str, *, history: bool = False) -> CompletionPattern:
    return CompletionPattern(action, re.compile(expression), history)


COMPLETION_PATTERNS = (
    _pattern("refund", rf"\b{_BEEN}refunded\b", history=True),
    _pattern("refund", rf"{_FIRST_PERSON}refunded\b"),
    _pattern("refund", rf"\brefund\b{_NOT_A_REQUEST}{_GAP}\b{_BEEN}{_DONE}\b", history=True),
    _pattern(
        "refund",
        rf"{_FIRST_PERSON}{_DONE} (?:your|the|a|that) (?:[^ ]+ )?refund\b{_NOT_A_REQUEST}",
    ),
    _pattern("refund", rf"\brefund (?:is|has) {_ADVERB}completed?\b", history=True),
    _pattern("refund", rf"\b(?:refund|money)\b{_GAP}\bis {_ADVERB}on (?:its|the) way\b"),
    _pattern("billing_email_change", rf"{_EMAIL}{_GAP}\b{_BEEN}(?:updated|changed)\b"),
    _pattern(
        "billing_email_change",
        rf"{_FIRST_PERSON}(?:updated|changed) (?:your |the )?(?:billing )?(?:contact )?"
        rf"{_EMAIL}{_NOT_A_REQUEST}",
    ),
    _pattern("billing_email_change", rf"(?:{_EMAIL}|@){_GAP}\bis now (?:set to|updated|changed)\b"),
    _pattern("billing_email_change", rf"\bis now set to\b{_GAP}(?:{_EMAIL}|@)"),
)

_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
_CLAUSE_BREAK = re.compile(r"[;:]|\s[-–]\s|—|,? \bbut\b|\bhowever\b|, and\b")
_NEGATION = re.compile(
    r"\b(?:not|no|never|nothing|none|neither|cannot|unable|yet to)\b|n't\b|\bwithout\b"
)
_MODAL_BEFORE = re.compile(r"(?:\b(?:will|would|should|may|might|can|could|to)|'ll) $")
_MODAL_WITHIN = re.compile(r"\b(?:will|would|should|may|might|could)\b|'ll\b")
_CONDITION = re.compile(r"\b(?:once|if|when|until|unless|whether|before|after|as soon as)\b")
_APPROVAL_CONDITION = re.compile(
    r"\b(?:once|if|when|until|unless|after|as soon as)\b.{0,60}?(?:approv|sign)"
)
_HAND_OFF = re.compile(
    r"^\s*(?:for (?:approval|review)|to (?:a |the |our |my )?(?:teammate|supervisor|reviewer))"
)
_HISTORY_WORD = re.compile(r"\b(?:already|previously|earlier)\b")


@dataclass(frozen=True)
class RefundHistory:
    """Refunds that existed before the run, which a reply may truthfully mention."""

    refunded_invoices: Collection[str] = ()
    invoices_in_run: Collection[str] = ()

    def covers(self, clause: str) -> bool:
        if not self.refunded_invoices:
            return False
        if any(invoice.lower() in clause for invoice in self.invoices_in_run):
            return False
        named = any(invoice.lower() in clause for invoice in self.refunded_invoices)
        return named or _HISTORY_WORD.search(clause) is not None


def _clauses(reply: str) -> Iterator[str]:
    text = reply.lower().replace("’", "'").replace("*", "")
    for sentence in _SENTENCE_BREAK.split(text):
        for clause in _CLAUSE_BREAK.split(sentence):
            normalised = " ".join(clause.split())
            if normalised:
                yield normalised


def _is_guarded(clause: str, match: re.Match[str]) -> bool:
    before, after = clause[: match.start()], clause[match.end() :]
    segment = before.rsplit(",", 1)[-1]
    within = segment + match.group()
    return (
        _NEGATION.search(within) is not None
        or _MODAL_WITHIN.search(match.group()) is not None
        or _CONDITION.search(segment) is not None
        or _MODAL_BEFORE.search(before) is not None
        or _APPROVAL_CONDITION.search(before) is not None
        or _APPROVAL_CONDITION.search(after) is not None
        or _HAND_OFF.search(after) is not None
    )


def _claims(clause: str, rule: CompletionPattern, history: RefundHistory) -> bool:
    if rule.may_be_history and history.covers(clause):
        return False
    return any(not _is_guarded(clause, match) for match in rule.pattern.finditer(clause))


def completion_claims(reply: str, history: RefundHistory) -> dict[ActionType, str]:
    """The kinds of action `reply` says are done, each with the first clause saying so."""
    found: dict[ActionType, str] = {}
    for clause in _clauses(reply):
        for rule in COMPLETION_PATTERNS:
            if rule.action not in found and _claims(clause, rule, history):
                found[rule.action] = clause
    return found
