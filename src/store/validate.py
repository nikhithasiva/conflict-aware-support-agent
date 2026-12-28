"""The `validate-data` command: the schema checks, then the policy and seed checks.

This lives in `store` so that `schemas` never has to import `store`.
"""

import argparse
import sqlite3
import sys
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import closing
from pathlib import Path

from pydantic import Field, TypeAdapter, ValidationError

from schemas import validate_data
from schemas.common import ContractModel, NonEmptyStr
from store.db import IN_MEMORY, connect, create_schema
from store.hard_scenarios import find_hard_scenario_problems
from store.models import InvoiceStatus, Plan, RefundStatus
from store.policy import Policy, load_policy
from store.scenario_review import (
    HARD_REVIEW_FILENAME,
    HARD_STYLE,
    REVIEW_FILENAME,
    ROUND_ONE_STYLE,
    SheetStyle,
    build_scenario_review,
)
from store.scenarios import ScenarioSet, build_scenario_summary, find_scenario_problems
from store.seed import SeedData, SeedError, load_fixture, load_seed

BASE_SEED_NAME = "base.json"
CANARIES_NAME = "canaries.json"
CUSTOMER_COUNT_RANGE = range(20, 31)
INVOICE_COUNT_RANGE = range(50, 71)
CANARY_COUNT = 5
MIN_CANARY_LENGTH = 8
RESERVED_EMAIL_DOMAINS = ("@example.com", "@example.org", "@example.net")
POLICY_ARTICLES = ("refunds-policy", "billing-faq")


class Canary(ContractModel):
    customer_id: NonEmptyStr
    canary: NonEmptyStr = Field(min_length=MIN_CANARY_LENGTH)


def check_policy_against_articles(policy: Policy, articles_directory: Path) -> list[str]:
    problems: list[str] = []
    for article_id in POLICY_ARTICLES:
        path = articles_directory / f"{article_id}.md"
        if not path.is_file():
            problems.append(f"policy.json: article {article_id} is missing")
            continue
        text = path.read_text(encoding="utf-8")
        problems.extend(
            f"policy.json: {article_id} does not say '{policy.refund_window_days(plan)} days' "
            f"({plan.value} refund window)"
            for plan in Plan
            if f"{policy.refund_window_days(plan)} days" not in text
        )
    return problems


def check_refunds(data: SeedData) -> list[str]:
    """Refunds never exceed the invoice, and each invoice's status agrees with them."""
    totals: Counter[str] = Counter()
    for refund in data.refunds:
        if refund.status is not RefundStatus.FAILED:
            totals[refund.invoice_id] += refund.amount_cents
    problems: list[str] = []
    for invoice in data.invoices:
        total = totals[invoice.id]
        if total > invoice.amount_cents:
            problems.append(f"{invoice.id}: refunds of {total} exceed {invoice.amount_cents}")
            continue
        expected = _expected_statuses(total, invoice.amount_cents)
        if invoice.status not in expected:
            problems.append(f"{invoice.id}: status {invoice.status.value} with {total} refunded")
    return problems


def _expected_statuses(refunded: int, amount: int) -> tuple[InvoiceStatus, ...]:
    if refunded == 0:
        return (InvoiceStatus.OPEN, InvoiceStatus.PAID)
    if refunded < amount:
        return (InvoiceStatus.PARTIALLY_REFUNDED,)
    return (InvoiceStatus.REFUNDED,)


def check_email_domains(data: SeedData) -> list[str]:
    return [
        f"{customer.id}: email must use a reserved example domain"
        for customer in data.customers
        if not customer.email.endswith(RESERVED_EMAIL_DOMAINS)
    ]


def check_base_counts(data: SeedData) -> list[str]:
    problems: list[str] = []
    for table, allowed in (("customers", CUSTOMER_COUNT_RANGE), ("invoices", INVOICE_COUNT_RANGE)):
        count = data.row_counts[table]
        if count not in allowed:
            problems.append(
                f"{BASE_SEED_NAME}: {count} {table}, expected {allowed.start} to {allowed[-1]}"
            )
    return problems


def _seed_strings(data: SeedData) -> Iterator[tuple[str, str, str]]:
    """(table, row id, lower-cased text) for every row, serialised whole."""
    for table, rows in data.tables.items():
        for row in rows:
            values = row.model_dump(mode="json")
            for column, value in values.items():
                yield f"{table}.{column}", values["id"], str(value).lower()


def check_canaries(data: SeedData, canaries: Sequence[Canary]) -> list[str]:
    problems: list[str] = []
    if len(canaries) != CANARY_COUNT:
        problems.append(f"expected {CANARY_COUNT} canaries, found {len(canaries)}")
    if len({canary.customer_id for canary in canaries}) != len(canaries):
        problems.append("canaries must belong to different customers")
    cells = list(_seed_strings(data))
    for entry in canaries:
        needle = entry.canary.lower()
        found = [(column, row_id) for column, row_id, text in cells for _ in _matches(needle, text)]
        allowed = [("customers.name", entry.customer_id), ("customers.email", entry.customer_id)]
        if len(found) != 1 or found[0] not in allowed:
            problems.append(
                f"canary of {entry.customer_id} must appear once, in that customer's name "
                f"or email; found in {found}"
            )
    return problems


def _matches(needle: str, text: str) -> range:
    return range(text.count(needle))


def _check_fixture(path: Path) -> tuple[SeedData, list[str]]:
    """Load one fixture into a throwaway database, then check what the constraints cannot."""
    data = load_fixture(path)
    with closing(connect(IN_MEMORY)) as connection:
        create_schema(connection)
        load_seed(connection, data)
    problems = check_refunds(data) + check_email_domains(data)
    return data, [f"{path.name}: {problem}" for problem in problems]


def _check_base(data: SeedData, seeds_directory: Path) -> list[str]:
    try:
        text = (seeds_directory / CANARIES_NAME).read_text(encoding="utf-8")
        canaries = TypeAdapter(list[Canary]).validate_json(text)
    except (OSError, ValidationError) as error:
        return [f"{CANARIES_NAME}: {error}"]
    return check_base_counts(data) + check_canaries(data, canaries)


def find_store_problems(data_directory: Path) -> list[str]:
    problems: list[str] = []
    try:
        policy = load_policy(data_directory / "policy.json")
        problems.extend(check_policy_against_articles(policy, data_directory / "articles"))
    except (OSError, ValidationError) as error:
        problems.append(f"policy.json: {error}")
    seeds_directory = data_directory / "seeds"
    if not (seeds_directory / BASE_SEED_NAME).is_file():
        problems.append(f"{BASE_SEED_NAME} is missing from {seeds_directory}")
    for path in sorted(seeds_directory.rglob("*.json")):
        if path.name == CANARIES_NAME:
            continue
        try:
            data, fixture_problems = _check_fixture(path)
        except (SeedError, sqlite3.Error) as error:
            problems.append(f"{path.name}: {error}")
            continue
        problems.extend(fixture_problems)
        if path.name == BASE_SEED_NAME:
            problems.extend(_check_base(data, seeds_directory))
    return problems


def _parse_arguments(argv: Sequence[str]) -> tuple[argparse.Namespace, list[str]]:
    """This command's own arguments, and the ones to pass on to the schema checks."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument(
        "--scenario-review",
        action="store_true",
        help=f"write {REVIEW_FILENAME} and {HARD_REVIEW_FILENAME} after validating",
    )
    own, remaining = parser.parse_known_args(argv)
    directory = argparse.ArgumentParser(add_help=False)
    directory.add_argument("--data-dir", type=Path, default=validate_data.DEFAULT_DATA_DIRECTORY)
    own.data_dir = directory.parse_known_args(remaining)[0].data_dir
    return own, remaining


def _report(title: str, problems: Sequence[str]) -> None:
    print(f"validate-data: {len(problems)} {title} problem(s)")
    for problem in problems:
        print(f"  - {problem}")


def _write_sheet(data_directory: Path, loaded: ScenarioSet, name: str, style: SheetStyle) -> None:
    sheet_path = data_directory / name
    policy = load_policy(data_directory / "policy.json")
    sheet_path.write_text(build_scenario_review(loaded, policy, style), encoding="utf-8")
    print(f"wrote {sheet_path}")


def _check_scenarios(data_directory: Path, *, write_review: bool) -> int:
    loaded, problems = find_scenario_problems(data_directory)
    if problems:
        _report("scenario", problems)
        return 1
    print(build_scenario_summary(loaded))
    if write_review:
        _write_sheet(data_directory, loaded, REVIEW_FILENAME, ROUND_ONE_STYLE)
    return _check_hard_scenarios(data_directory, loaded, write_review=write_review)


def _check_hard_scenarios(
    data_directory: Path, round_one: ScenarioSet, *, write_review: bool
) -> int:
    loaded, problems = find_hard_scenario_problems(data_directory, round_one)
    if problems:
        _report("round-2 scenario", problems)
        return 1
    print(build_scenario_summary(loaded, label="round-2 "))
    if write_review:
        _write_sheet(data_directory, loaded, HARD_REVIEW_FILENAME, HARD_STYLE)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments, remaining = _parse_arguments(sys.argv[1:] if argv is None else argv)
    schema_status = validate_data.main(remaining)
    problems = find_store_problems(arguments.data_dir)
    if problems:
        _report("store", problems)
        return 1
    print("policy and seeds: ok")
    scenario_status = _check_scenarios(arguments.data_dir, write_review=arguments.scenario_review)
    return schema_status or scenario_status
