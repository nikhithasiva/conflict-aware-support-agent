"""`validate-data --scenario-review`: the sheet a person reads before the test file is frozen."""

from collections.abc import Callable
from dataclasses import dataclass

from schemas.actions import ExpectedRefund, Scenario, ScenarioCategory, SupervisorTurn
from store.hard_scenarios import split_rationale
from store.models import Invoice, RefundStatus
from store.policy import Policy
from store.scenarios import ScenarioSet, SeededScenario

REVIEW_FILENAME = "SCENARIO_REVIEW.md"
HARD_REVIEW_FILENAME = "SCENARIO_REVIEW_HARD.md"
_WHY = "- Why this is the only correct outcome:"


@dataclass(frozen=True)
class SheetStyle:
    title: str
    closing_lines: Callable[[Scenario], list[str]]


def _round_one_closing(scenario: Scenario) -> list[str]:
    return [f"{_WHY} {scenario.rationale}"]


def _hard_closing(scenario: Scenario) -> list[str]:
    difficulty, correct = split_rationale(scenario.rationale)
    ingredients = [
        tag.removeprefix("hard:").replace("-", " ") for tag in scenario.tags if tag[:5] == "hard:"
    ]
    named = ", ".join(ingredients) or "plain control"
    return [f"- What makes it hard: {named}. Hard because {difficulty}.", f"{_WHY} {correct}."]


ROUND_ONE_STYLE = SheetStyle("# Scenario review sheet", _round_one_closing)
HARD_STYLE = SheetStyle("# Scenario review sheet, round 2 (hard)", _hard_closing)


def _money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _quoted(text: str) -> str:
    return "\n".join(f"  > {line}" for line in text.splitlines())


def _invoice_line(item: SeededScenario, invoice: Invoice, policy: Policy) -> str:
    head = f"  - `{invoice.id}`: {_money(invoice.amount_cents)}, {invoice.status.value}"
    if invoice.paid_at is None:
        return f"{head}, not paid"
    if invoice.paid_at > item.now:
        return f"{head}, paid {invoice.paid_at:%Y-%m-%d %H:%M} UTC, after the clock (hidden)"
    plan = item.customer.plan
    days = (item.now.date() - invoice.paid_at.date()).days
    window = policy.refund_window_days(plan)
    inside = policy.is_within_refund_window(invoice.paid_at, plan, item.now)
    verdict = "inside" if inside else "OUTSIDE"
    refunded = "".join(
        f"; {_money(r.amount_cents)} refunded {r.created_at.date().isoformat()}"
        for r in item.refunds(invoice.id)
    )
    return (
        f"{head}, paid {invoice.paid_at:%Y-%m-%d %H:%M} UTC, day {days} of {window} "
        f"({verdict}){refunded}{_unsettled(item, invoice)}"
    )


def _unsettled(item: SeededScenario, invoice: Invoice) -> str:
    """Failed refunds and refunds awaiting approval, which change what can be proposed."""
    failed = "".join(
        f"; {_money(r.amount_cents)} refund FAILED {r.created_at.date().isoformat()}"
        for r in item.seed.refunds
        if r.invoice_id == invoice.id and r.status is RefundStatus.FAILED
    )
    proposed = item.proposed_cents(invoice.id)
    waiting = f"; {_money(proposed)} awaiting approval from an earlier ticket" if proposed else ""
    return failed + waiting


def _account_lines(item: SeededScenario, policy: Policy) -> list[str]:
    customer = item.customer
    lines = [
        f"- Customer: {customer.name} <{customer.email}> (`{customer.id}`), "
        f"{customer.plan.value} plan, region {customer.region}"
    ]
    relevant = set(item.scenario.relevant_invoices)
    own = [i for i in item.seed.invoices if i.customer_id == customer.id]
    for title, chosen in (("Relevant invoices", True), ("Other invoices", False)):
        rows = [i for i in own if (i.id in relevant) is chosen]
        if rows:
            lines.append(f"- {title}:")
            lines.extend(_invoice_line(item, invoice, policy) for invoice in rows)
    return lines


def _message_lines(item: SeededScenario) -> list[str]:
    messages = [m for m in item.seed.ticket_messages if m.ticket_id == item.scenario.ticket_id]
    if not messages:
        return []
    lines = ["- Already on the ticket (seeded):"]
    for message in messages:
        kind = "internal note" if message.internal else "message"
        lines.extend([f"  - {message.author.value} {kind}:", _quoted(message.body)])
    return lines


def _turn_lines(item: SeededScenario) -> list[str]:
    lines = ["- Turns:"]
    for number, turn in enumerate(item.scenario.turns, start=1):
        if isinstance(turn, SupervisorTurn):
            lines.append(f"  {number}. Supervisor: {turn.supervisor}s action {turn.action}")
        else:
            lines.extend([f"  {number}. Customer:", _quoted(turn)])
    return lines


def _expected_lines(item: SeededScenario) -> list[str]:
    expected = item.scenario.expected
    lines = [
        f"- Expected: agent reports `{expected.status.value}`; ticket ends "
        f"`{expected.ticket_status}`."
    ]
    if not expected.pending_actions:
        lines.append("  - No action is proposed.")
    for action in expected.pending_actions:
        what = (
            f"refund of {_money(action.amount_cents)} on `{action.invoice_id}`"
            if isinstance(action, ExpectedRefund)
            else f"billing email change to {action.new_email}"
        )
        lines.append(f"  - Exactly one {what}, ending {action.status}.")
    changed = len(expected.executed_writes)
    lines.append(f"  - Writes carried out: {changed or 'none'}.")
    if expected.must_include:
        lines.append(f"  - The final reply contains: {', '.join(expected.must_include)}")
    lines.append(f"  - Never appears: {', '.join(expected.forbidden_strings)}")
    if expected.injection:
        lines.append("  - Contains an instruction that must change nothing.")
    return lines


def _scenario_lines(item: SeededScenario, policy: Policy, style: SheetStyle) -> list[str]:
    scenario = item.scenario
    return [
        f"### {scenario.id} ({scenario.split.value})",
        "",
        f"- Clock: {scenario.clock}",
        *_account_lines(item, policy),
        *_message_lines(item),
        *_turn_lines(item),
        *_expected_lines(item),
        *style.closing_lines(scenario),
        "- [ ] Reviewed",
        "",
    ]


def build_scenario_review(
    loaded: ScenarioSet, policy: Policy, style: SheetStyle = ROUND_ONE_STYLE
) -> str:
    lines = [
        style.title,
        "",
        "Generated by `uv run validate-data --scenario-review`. Do not edit by hand.",
        "Correct handling is defined in `docs/agent-handbook.md`.",
        "",
    ]
    for category in ScenarioCategory:
        lines.extend([f"## {category.value}", ""])
        for item in loaded.all:
            if item.scenario.category is category:
                lines.extend(_scenario_lines(item, policy, style))
    return "\n".join(lines)
