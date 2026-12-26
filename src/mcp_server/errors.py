"""Typed results. A tool never raises across its boundary: it returns one of these."""

from enum import StrEnum

from pydantic import BaseModel, JsonValue, SerializeAsAny

from schemas.common import ContractModel


class ErrorCode(StrEnum):
    NOT_FOUND = "not_found"
    OUT_OF_SCOPE = "out_of_scope"
    INVALID_INPUT = "invalid_input"
    IDEMPOTENCY_CONFLICT = "idempotency_conflict"
    POLICY_CHECK_REQUIRED = "policy_check_required"
    POLICY_NOT_CONSISTENT = "policy_not_consistent"
    POLICY_CHECK_FAILED = "policy_check_failed"
    INVOICE_NOT_REFUNDABLE = "invoice_not_refundable"
    AMOUNT_EXCEEDS_REFUNDABLE = "amount_exceeds_refundable"
    FORBIDDEN = "forbidden"
    ALREADY_DECIDED = "already_decided"
    INTERNAL_ERROR = "internal_error"


class Refused(Exception):
    """A rule said no. `message` is shown to the caller, so it never carries another
    customer's data."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ErrorDetail(ContractModel):
    code: ErrorCode
    message: str


class ToolResult[Data: BaseModel](ContractModel):
    """`data` is set exactly when `ok`; `error` exactly when not."""

    ok: bool
    data: SerializeAsAny[Data] | None = None
    error: ErrorDetail | None = None

    def payload(self) -> dict[str, JsonValue]:
        """The wire form: `{"ok": true, "data": ...}` or `{"ok": false, "error": ...}`."""
        absent = "error" if self.ok else "data"
        return self.model_dump(mode="json", exclude={absent})

    def unwrap(self) -> Data:
        """The data of a successful call; raises `Refused` for a failed one."""
        if self.data is None:
            assert self.error is not None
            raise Refused(self.error.code, self.error.message)
        return self.data
