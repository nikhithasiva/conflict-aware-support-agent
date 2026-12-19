"""Step 3: one model call reads the ticket and the retrieved passages and returns a verdict with
quoted evidence. Code then verifies every quote; a failure retries once with the reason shown."""

from harness import Step, StepContext
from pipeline.chat import StepChat
from pipeline.inputs import TicketInput
from pipeline.prompting import load_prompt, ticket_and_passages
from pipeline.quotes import quotes_validator
from pipeline.retrieve import RETRIEVE_STEP
from schemas.article import Passage
from schemas.check import CheckOutput

CHECK_STEP = "check"


def retrieved_passages(context: StepContext[TicketInput]) -> list[Passage]:
    return [p for p in context.output(RETRIEVE_STEP, list) if isinstance(p, Passage)]


def check_message(ticket_text: str, passages: list[Passage], previous_failure: str | None) -> str:
    message = ticket_and_passages(ticket_text, passages)
    if previous_failure is None:
        return message
    return (
        f"{message}\n\nYOUR PREVIOUS ANSWER WAS REJECTED: {previous_failure}\n"
        "Answer again. Every quote must be copied exactly, character for character, from the "
        "text of a passage of the article named in its claim."
    )


def check_step(chat: StepChat) -> Step[TicketInput, CheckOutput]:
    def run(context: StepContext[TicketInput]) -> CheckOutput:
        user = check_message(
            context.input.text, retrieved_passages(context), context.previous_failure
        )
        return chat.ask(context, load_prompt("check_system"), user, CheckOutput)

    return Step(CHECK_STEP, run, validator=quotes_validator)
