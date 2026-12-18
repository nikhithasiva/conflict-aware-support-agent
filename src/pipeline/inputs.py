"""What a pipeline is given for one ticket: the customer's message, never the ground truth."""

from schemas.common import ContractModel, NonEmptyStr


class TicketInput(ContractModel):
    id: NonEmptyStr
    text: NonEmptyStr
