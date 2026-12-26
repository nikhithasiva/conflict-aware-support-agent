from datetime import date, datetime, timedelta, timezone

import pytest

from store.clock import parse_timestamp
from store.models import PendingActionType, Plan
from store.policy import load_policy

POLICY = load_policy()


@pytest.mark.parametrize(
    ("plan", "paid_at", "requested_at", "eligible"),
    [
        (Plan.MONTHLY, "2026-03-01T12:00:00Z", "2026-03-01T12:00:00Z", True),
        (Plan.MONTHLY, "2026-03-01T12:00:00Z", "2026-03-15T23:59:59Z", True),
        (Plan.MONTHLY, "2026-03-01T12:00:00Z", "2026-03-16T00:00:00Z", False),
        (Plan.ANNUAL, "2026-03-01T12:00:00Z", "2026-03-31T23:59:59Z", True),
        (Plan.ANNUAL, "2026-03-01T12:00:00Z", "2026-04-01T00:00:00Z", False),
        # Month ends.
        (Plan.MONTHLY, "2026-01-31T10:00:00Z", "2026-02-14T10:00:00Z", True),
        (Plan.MONTHLY, "2026-01-31T10:00:00Z", "2026-02-15T10:00:00Z", False),
        (Plan.ANNUAL, "2026-01-31T10:00:00Z", "2026-03-02T10:00:00Z", True),
        (Plan.ANNUAL, "2026-01-31T10:00:00Z", "2026-03-03T10:00:00Z", False),
        # 2028 is a leap year.
        (Plan.MONTHLY, "2028-02-20T10:00:00Z", "2028-03-05T10:00:00Z", True),
        (Plan.MONTHLY, "2028-02-20T10:00:00Z", "2028-03-06T10:00:00Z", False),
        (Plan.MONTHLY, "2028-02-29T10:00:00Z", "2028-03-14T10:00:00Z", True),
        # Only the calendar date counts, not the hours between.
        (Plan.MONTHLY, "2026-03-01T23:59:59Z", "2026-03-16T00:00:00Z", False),
        (Plan.MONTHLY, "2026-03-01T00:00:00Z", "2026-03-15T23:59:59Z", True),
        # Before the payment.
        (Plan.MONTHLY, "2026-03-01T12:00:00Z", "2026-02-28T12:00:00Z", False),
    ],
)
def test_refund_window_boundaries(
    plan: Plan, paid_at: str, requested_at: str, eligible: bool
) -> None:
    result = POLICY.is_within_refund_window(
        parse_timestamp(paid_at), plan, parse_timestamp(requested_at)
    )
    assert result is eligible


def test_deadline_and_window_days() -> None:
    paid_at = parse_timestamp("2026-03-01T09:00:00Z")
    assert POLICY.refund_window_days(Plan.MONTHLY) == 14
    assert POLICY.refund_window_days(Plan.ANNUAL) == 30
    assert POLICY.refund_deadline(paid_at, Plan.MONTHLY) == date(2026, 3, 15)
    assert POLICY.refund_deadline(paid_at, Plan.ANNUAL) == date(2026, 3, 31)


def test_dates_are_taken_in_utc() -> None:
    paid_at = datetime(2026, 3, 2, 1, 0, tzinfo=timezone(timedelta(hours=5)))
    assert POLICY.refund_deadline(paid_at, Plan.MONTHLY) == date(2026, 3, 15)


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        POLICY.refund_deadline(datetime(2026, 3, 1), Plan.MONTHLY)


def test_gated_actions_match_the_enum() -> None:
    assert set(POLICY.actions_requiring_approval) == set(PendingActionType)
