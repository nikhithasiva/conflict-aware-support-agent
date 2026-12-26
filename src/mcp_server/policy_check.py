"""`check_policy`'s model work: the Phase 1 retrieve and check steps as a harness pipeline."""

import logging
import uuid
from typing import Any, Protocol

from harness import Pipeline, RunOutcome, RunSettings, Step
from mcp_server.errors import ErrorCode, Refused
from pipeline.chat import StepChat
from pipeline.check import CHECK_STEP, check_step
from pipeline.inputs import TicketInput
from pipeline.models_adapter import ChatModel
from pipeline.retrieve import Retriever, retrieve_step
from schemas.check import CheckOutput

logger = logging.getLogger(__name__)


class PolicyChecker(Protocol):
    def check(self, ticket_id: str, question: str) -> CheckOutput:
        """The verified verdict, or `Refused` with `policy_check_failed`."""
        ...


class PipelinePolicyChecker:
    """Traced, cached, budgeted, with one retry when a quote cannot be verified."""

    def __init__(
        self, retriever: Retriever, chat: ChatModel, model: str, settings: RunSettings
    ) -> None:
        steps: list[Step[TicketInput, Any]] = [
            retrieve_step(retriever),
            check_step(StepChat(chat, model, repeat=1)),
        ]
        self._pipeline: Pipeline[TicketInput, CheckOutput | None] = Pipeline(
            "check_policy", steps, _verified_output, settings
        )

    def check(self, ticket_id: str, question: str) -> CheckOutput:
        trace_id = f"check_policy-{uuid.uuid4().hex}"
        run = self._pipeline.run(TicketInput(id=ticket_id, text=question), trace_id=trace_id)
        if run.result is None:
            logger.warning("check_policy failed; see trace %s", trace_id)
            raise Refused(
                ErrorCode.POLICY_CHECK_FAILED,
                f"The policy check could not be completed, so nothing was stored (trace "
                f"{trace_id}). Escalate the ticket if it cannot be answered without it.",
            )
        return run.result


def _verified_output(outcome: RunOutcome[TicketInput]) -> CheckOutput | None:
    if outcome.failure is not None:
        logger.warning("%s step: %s", outcome.failure.step, outcome.failure.reason)
        return None
    return outcome.output(CHECK_STEP, CheckOutput)
