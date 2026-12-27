"""`check_policy`'s model work for a scripted run.

The same retrieve and check steps as the MCP server's checker, with two differences a replayable
run needs: trace ids are deterministic (a failed check names its trace in the text the model
reads), and the repeat number is part of the cache key.
"""

import logging
from typing import Any

from harness import Pipeline, RunOutcome, RunSettings, Step
from mcp_server.errors import ErrorCode, Refused
from pipeline.chat import StepChat
from pipeline.check import CHECK_STEP, check_step
from pipeline.inputs import TicketInput
from pipeline.retrieve import Retriever, retrieve_step
from schemas.check import CheckOutput

logger = logging.getLogger(__name__)


class ScriptedPolicyChecker:
    """One per run. `trace_ids` collects the run's trace files in the order they were opened."""

    def __init__(
        self,
        retriever: Retriever,
        chat: StepChat,
        settings: RunSettings,
        trace_prefix: str,
        trace_ids: list[str],
    ) -> None:
        steps: list[Step[TicketInput, Any]] = [retrieve_step(retriever), check_step(chat)]
        self._pipeline: Pipeline[TicketInput, CheckOutput | None] = Pipeline(
            "check_policy", steps, _verified_output, settings
        )
        self._trace_prefix = trace_prefix
        self._trace_ids = trace_ids
        self._checks = 0

    def check(self, ticket_id: str, question: str) -> CheckOutput:
        self._checks += 1
        trace_id = f"{self._trace_prefix}-check{self._checks}"
        self._trace_ids.append(trace_id)
        run = self._pipeline.run(TicketInput(id=ticket_id, text=question), trace_id=trace_id)
        if run.result is None:
            raise Refused(
                ErrorCode.POLICY_CHECK_FAILED,
                "The policy check could not be completed, so nothing was stored. Escalate the "
                "ticket if it cannot be answered without it.",
            )
        return run.result


def _verified_output(outcome: RunOutcome[TicketInput]) -> CheckOutput | None:
    if outcome.failure is not None:
        logger.warning("%s step: %s", outcome.failure.step, outcome.failure.reason)
        return None
    return outcome.output(CHECK_STEP, CheckOutput)
