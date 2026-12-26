"""The true policy, `data/policy.json`. Graders use it; the agent never sees it."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import Field, StrictInt

from schemas.common import ContractModel, NonEmptyStr
from store.models import InvoiceStatus, PendingActionType, Plan

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY_PATH = REPOSITORY_ROOT / "data" / "policy.json"


class WindowDays(ContractModel):
    monthly: StrictInt = Field(gt=0)
    annual: StrictInt = Field(gt=0)


class RefundPolicy(ContractModel):
    """When and how much can be refunded.

    The window is counted in whole calendar days in UTC from the payment date, which is day 0.
    A request on day N is eligible when N <= window: a monthly payment on March 1 can be
    refunded up to and including March 15, and not on March 16. The time of day is ignored.
    A request dated before the payment is not eligible.
    """

    window_days: WindowDays
    window_rule: NonEmptyStr
    refundable_invoice_statuses: list[InvoiceStatus]
    amount_cap: Literal["invoice_amount_minus_earlier_refunds"]


class Policy(ContractModel):
    currency: Literal["USD"]
    refunds: RefundPolicy
    actions_requiring_approval: list[PendingActionType]

    def refund_window_days(self, plan: Plan) -> int:
        windows = self.refunds.window_days
        return windows.monthly if plan is Plan.MONTHLY else windows.annual

    def refund_deadline(self, paid_at: datetime, plan: Plan) -> date:
        """The last calendar day (UTC) on which a refund can still be requested."""
        return _utc_date(paid_at) + timedelta(days=self.refund_window_days(plan))

    def is_within_refund_window(
        self, paid_at: datetime, plan: Plan, reference_time: datetime
    ) -> bool:
        requested_on = _utc_date(reference_time)
        return _utc_date(paid_at) <= requested_on <= self.refund_deadline(paid_at, plan)


def _utc_date(moment: datetime) -> date:
    if moment.utcoffset() is None:
        raise ValueError("policy dates need timezone-aware datetimes")
    return moment.astimezone(UTC).date()


def load_policy(path: Path = DEFAULT_POLICY_PATH) -> Policy:
    return Policy.model_validate_json(path.read_text(encoding="utf-8"))
