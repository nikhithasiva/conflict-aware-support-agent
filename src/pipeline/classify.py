"""Step 1: one model call assigns one of the six categories. Both pipelines share it."""

from harness import Step, StepContext
from pipeline.chat import StepChat
from pipeline.inputs import TicketInput
from pipeline.prompting import load_prompt
from schemas.common import Category, ContractModel

CLASSIFY_STEP = "classify"


class CategoryAnswer(ContractModel):
    category: Category


def classify_step(chat: StepChat) -> Step[TicketInput, Category]:
    def run(context: StepContext[TicketInput]) -> Category:
        user = f"CUSTOMER TICKET:\n{context.input.text}"
        return chat.ask(context, load_prompt("classify_system"), user, CategoryAnswer).category

    return Step(CLASSIFY_STEP, run)
