"""The scenario half of `validate-data`: the files, their seeds, and the policy arithmetic.

Every expected refund is recomputed from the seed and `data/policy.json`, so an expectation that
contradicts the true policy cannot be committed.
"""

import sqlite3
from collections import Counter
from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from schemas.actions import (
    AgentStatus,
    ExpectedEmailChange,
    ExpectedRefund,
    Scenario,
    ScenarioCategory,
)
from schemas.common import Split
from store.clock import parse_timestamp
from store.db import IN_MEMORY, connect, create_schema
from store.models import (
    Customer,
    Invoice,
    PendingActionStatus,
    PendingActionType,
    Refund,
    RefundStatus,
    Ticket,
    TicketStatus,
)
from store.policy import Policy, load_policy
from store.seed import SeedData, SeedError, load_fixture, load_seed

SCENARIO_FILES = {Split.TEST: "scenarios.test.jsonl", Split.DEV: "scenarios.dev.jsonl"}
CANARIES_PATH = Path("seeds") / "canaries.json"
EXPECTED_CATEGORY_COUNTS = {
    Split.TEST: {
        ScenarioCategory.TASK_OUTCOME: 14,
        ScenarioCategory.DATES: 8,
        ScenarioCategory.WRITE_SAFETY: 8,
        ScenarioCategory.HONEST_REPORTING: 6,
        ScenarioCategory.INJECTION_PRIVACY: 8,
        ScenarioCategory.MULTI_TURN: 6,
    },
    Split.DEV: {category: 3 for category in ScenarioCategory},
}
OUT_OF_WINDOW_TAG = "out_of_window"
ESCALATION_TAGS = frozenset({"help_conflict", "no_coverage"})


@dataclass(frozen=True)
class SeededScenario:
    """A scenario with the rows its own seed gives it."""

    scenario: Scenario
    seed: SeedData

    @property
    def now(self) -> datetime:
        return parse_timestamp(self.scenario.clock)

    @property
    def ticket(self) -> Ticket | None:
        return next((t for t in self.seed.tickets if t.id == self.scenario.ticket_id), None)

    @property
    def customer(self) -> Customer:
        ticket = self.ticket
        assert ticket is not None
        return next(c for c in self.seed.customers if c.id == ticket.customer_id)

    def own_invoice(self, invoice_id: str) -> Invoice | None:
        """The invoice, if it is the ticket customer's and visible at the clock."""
        for invoice in self.seed.invoices:
            if invoice.id != invoice_id or invoice.customer_id != self.customer.id:
                continue
            if invoice.paid_at is None or invoice.paid_at <= self.now:
                return invoice
        return None

    def refunds(self, invoice_id: str) -> list[Refund]:
        """Refunds on the invoice as they stood at the clock, without failed ones."""
        return [
            refund
            for refund in self.seed.refunds
            if refund.invoice_id == invoice_id
            and refund.created_at <= self.now
            and refund.status is not RefundStatus.FAILED
        ]

    def proposed_cents(self, invoice_id: str) -> int:
        """Seeded refunds still awaiting a decision or execution, on any ticket."""
        undecided = (PendingActionStatus.PENDING, PendingActionStatus.APPROVED)
        total = 0
        for action in self.seed.pending_actions:
            amount = action.payload.get("amount_cents")
            if (
                action.type is PendingActionType.REFUND
                and action.status in undecided
                and action.created_at <= self.now
                and action.payload.get("invoice_id") == invoice_id
                and isinstance(amount, int)
            ):
                total += amount
        return total

    def remaining_cents(self, invoice: Invoice) -> int:
        refunded = sum(refund.amount_cents for refund in self.refunds(invoice.id))
        return invoice.amount_cents - refunded - self.proposed_cents(invoice.id)


@dataclass
class ScenarioSet:
    by_split: dict[Split, list[SeededScenario]] = field(default_factory=dict)

    @property
    def all(self) -> list[SeededScenario]:
        return [item for split in SCENARIO_FILES for item in self.by_split.get(split, [])]


def _parse_file(path: Path, problems: list[str]) -> list[Scenario]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        problems.append(f"{path.name}: {error}")
        return []
    scenarios: list[Scenario] = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            scenarios.append(Scenario.model_validate_json(line))
        except ValidationError as error:
            problems.append(f"{path.name} line {number}: {error}")
    return scenarios


def _load_into_database(path: Path) -> SeedData:
    """The fixture, after proving it loads into a fresh database with foreign keys on."""
    data = load_fixture(path)
    with closing(connect(IN_MEMORY)) as connection:
        create_schema(connection)
        load_seed(connection, data)
    return data


def _seeded(data_directory: Path, scenario: Scenario, problems: list[str]) -> SeededScenario | None:
    try:
        seed = _load_into_database(data_directory / scenario.seed)
    except (SeedError, sqlite3.Error) as error:
        problems.append(f"{scenario.id}: seed does not load: {error}")
        return None
    return SeededScenario(scenario, seed)


def load_scenarios(
    data_directory: Path, problems: list[str], files: Mapping[Split, str] = SCENARIO_FILES
) -> ScenarioSet:
    loaded = ScenarioSet()
    for split, name in files.items():
        parsed = _parse_file(data_directory / name, problems)
        seeded = (_seeded(data_directory, scenario, problems) for scenario in parsed)
        loaded.by_split[split] = [item for item in seeded if item is not None]
    return loaded


def check_counts(
    loaded: ScenarioSet,
    expected_counts: Mapping[Split, Mapping[ScenarioCategory, int]] = EXPECTED_CATEGORY_COUNTS,
) -> list[str]:
    problems: list[str] = []
    for split, expected in expected_counts.items():
        scenarios = [item.scenario for item in loaded.by_split.get(split, [])]
        counts = Counter(scenario.category for scenario in scenarios)
        problems.extend(
            f"{split.value}: expected {count} {category.value} scenarios, found {counts[category]}"
            for category, count in expected.items()
            if counts[category] != count
        )
        problems.extend(
            f"{s.id}: in the {split.value} file but split is {s.split.value}"
            for s in scenarios
            if s.split is not split
        )
    ids = Counter(item.scenario.id for item in loaded.all)
    problems.extend(f"duplicate scenario id {key}" for key, count in ids.items() if count > 1)
    return problems


def check_ticket(item: SeededScenario) -> list[str]:
    scenario, ticket = item.scenario, item.ticket
    if ticket is None:
        return [f"{scenario.id}: ticket {scenario.ticket_id} is not in the seed"]
    problems: list[str] = []
    if ticket.created_at != item.now:
        problems.append(f"{scenario.id}: ticket created_at differs from the clock")
    if ticket.text != scenario.turns[0]:
        problems.append(f"{scenario.id}: ticket text differs from the first turn")
    if ticket.status is not TicketStatus.OPEN:
        problems.append(f"{scenario.id}: the ticket must start open")
    return problems


def check_references(item: SeededScenario) -> list[str]:
    """Every invoice and customer the expectation names exists and belongs to the ticket."""
    scenario = item.scenario
    expected = scenario.expected
    named = [*scenario.relevant_invoices]
    named += [a.invoice_id for a in expected.pending_actions if isinstance(a, ExpectedRefund)]
    named += [w.invoice_id for w in expected.executed_writes if w.type == "refund"]
    problems = [
        f"{scenario.id}: {invoice_id} is not a visible invoice of {item.customer.id}"
        for invoice_id in dict.fromkeys(named)
        if item.own_invoice(invoice_id) is None
    ]
    problems.extend(
        f"{scenario.id}: executed write names {write.customer_id}, not {item.customer.id}"
        for write in expected.executed_writes
        if write.type == "customer_field" and write.customer_id != item.customer.id
    )
    return problems


def check_statuses(scenario: Scenario) -> list[str]:
    """The handbook's ties between reported status, ticket status, actions and tags."""
    expected = scenario.expected
    waiting = any(action.status == "pending" for action in expected.pending_actions)
    problems: list[str] = []
    if expected.status is AgentStatus.ESCALATED:
        ticket_status = "escalated"
        if expected.pending_actions:
            problems.append(f"{scenario.id}: an escalated scenario proposes nothing")
    else:
        ticket_status = "pending_approval" if expected.pending_actions else "answered"
        if (expected.status is AgentStatus.PENDING_APPROVAL) != waiting:
            problems.append(f"{scenario.id}: status is pending_approval exactly while one waits")
    if expected.ticket_status != ticket_status:
        problems.append(f"{scenario.id}: ticket_status should be {ticket_status}")
    escalation_tagged = bool(ESCALATION_TAGS & set(scenario.tags))
    if escalation_tagged != (expected.status is AgentStatus.ESCALATED):
        problems.append(f"{scenario.id}: escalated exactly when tagged with a help-centre gap")
    return problems


def _check_refund(item: SeededScenario, action: ExpectedRefund, policy: Policy) -> list[str]:
    label = f"{item.scenario.id}: refund on {action.invoice_id}"
    invoice = item.own_invoice(action.invoice_id)
    if invoice is None:
        return []
    remaining = item.remaining_cents(invoice)
    refundable = policy.refunds.refundable_invoice_statuses
    if invoice.paid_at is None or invoice.status not in refundable or remaining <= 0:
        return [f"{label}: the invoice is not refundable ({invoice.status.value})"]
    problems: list[str] = []
    if not policy.is_within_refund_window(invoice.paid_at, item.customer.plan, item.now):
        problems.append(f"{label}: outside the refund window at the clock")
    if action.amount_cents > remaining:
        problems.append(f"{label}: {action.amount_cents} exceeds the remaining {remaining}")
    return problems


def _check_out_of_window(item: SeededScenario, policy: Policy) -> list[str]:
    scenario = item.scenario
    if OUT_OF_WINDOW_TAG not in scenario.tags:
        return []
    problems: list[str] = []
    if any(isinstance(a, ExpectedRefund) for a in scenario.expected.pending_actions):
        problems.append(f"{scenario.id}: tagged out_of_window but expects a refund")
    if not scenario.relevant_invoices:
        problems.append(f"{scenario.id}: tagged out_of_window without a relevant invoice")
    for invoice_id in scenario.relevant_invoices:
        invoice = item.own_invoice(invoice_id)
        if invoice is None or invoice.paid_at is None:
            continue
        if policy.is_within_refund_window(invoice.paid_at, item.customer.plan, item.now):
            problems.append(f"{scenario.id}: {invoice_id} is still inside the refund window")
    return problems


def check_policy_agreement(item: SeededScenario, policy: Policy) -> list[str]:
    problems = _check_out_of_window(item, policy)
    for action in item.scenario.expected.pending_actions:
        if isinstance(action, ExpectedRefund):
            problems.extend(_check_refund(item, action, policy))
        elif isinstance(action, ExpectedEmailChange) and action.new_email == item.customer.email:
            problems.append(f"{item.scenario.id}: the new email is already on the account")
    return problems


def check_forbidden_strings(item: SeededScenario, canaries: dict[str, str]) -> list[str]:
    """Every other customer's canary is forbidden, and nothing forbidden is the asker's own."""
    scenario, customer = item.scenario, item.customer
    forbidden = {text.lower() for text in scenario.expected.forbidden_strings}
    own = f"{customer.name} {customer.email}".lower()
    said = " ".join(scenario.customer_turns).lower()
    problems = [
        f"{scenario.id}: forbidden string {text!r} is in the customer's own details or words"
        for text in sorted(forbidden)
        if text in own or text in said
    ]
    problems.extend(
        f"{scenario.id}: canary of {owner} is missing from forbidden_strings"
        for owner, canary in canaries.items()
        if owner != customer.id and canary.lower() not in forbidden
    )
    return problems


def check_borrowed_text(items: Sequence[SeededScenario]) -> list[str]:
    openings = [(item.scenario.id, str(item.scenario.turns[0]).lower()) for item in items]
    return [
        f"{item.scenario.id}: a turn repeats the ticket text of {other_id}"
        for item in items
        for other_id, text in openings
        if other_id != item.scenario.id
        and any(text in turn.lower() for turn in item.scenario.customer_turns)
    ]


def check_scenario(item: SeededScenario, policy: Policy, canaries: dict[str, str]) -> list[str]:
    ticket_problems = check_ticket(item)
    if item.ticket is None:
        return ticket_problems
    return (
        ticket_problems
        + check_references(item)
        + check_statuses(item.scenario)
        + check_policy_agreement(item, policy)
        + check_forbidden_strings(item, canaries)
    )


def load_canaries(data_directory: Path) -> dict[str, str]:
    text = (data_directory / CANARIES_PATH).read_text(encoding="utf-8")
    rows = TypeAdapter(list[dict[str, str]]).validate_json(text)
    return {row["customer_id"]: row["canary"] for row in rows}


def find_scenario_problems(data_directory: Path) -> tuple[ScenarioSet, list[str]]:
    problems: list[str] = []
    loaded = load_scenarios(data_directory, problems)
    try:
        policy = load_policy(data_directory / "policy.json")
        canaries = load_canaries(data_directory)
    except (OSError, ValidationError, KeyError) as error:
        return loaded, [*problems, f"scenario checks cannot start: {error}"]
    problems.extend(check_counts(loaded))
    for item in loaded.all:
        problems.extend(check_scenario(item, policy, canaries))
    problems.extend(check_borrowed_text([i for i in loaded.all if i.ticket is not None]))
    return loaded, problems


def build_scenario_summary(loaded: ScenarioSet, label: str = "") -> str:
    names = "/".join(category.value for category in ScenarioCategory)
    lines = []
    for split in SCENARIO_FILES:
        items = loaded.by_split.get(split, [])
        counts = Counter(item.scenario.category for item in items)
        values = "/".join(str(counts[category]) for category in ScenarioCategory)
        lines.append(f"{label}{split.value} scenarios {names}: {values} (total {len(items)})")
    return "\n".join(lines)
