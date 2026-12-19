"""Prompt text: system prompts are files under `prompts/`; user messages are built here."""

from collections.abc import Sequence
from functools import cache
from pathlib import Path

from schemas.article import Passage

PROMPTS_DIRECTORY = Path(__file__).parent / "prompts"


@cache
def load_prompt(name: str) -> str:
    return (PROMPTS_DIRECTORY / f"{name}.txt").read_text(encoding="utf-8").strip()


def format_passages(passages: Sequence[Passage]) -> str:
    return "\n\n".join(
        _format_passage(number, passage) for number, passage in enumerate(passages, start=1)
    )


def ticket_and_passages(ticket_text: str, passages: Sequence[Passage]) -> str:
    return f"CUSTOMER TICKET:\n{ticket_text}\n\nPASSAGES:\n\n{format_passages(passages)}"


def _format_passage(number: int, passage: Passage) -> str:
    return (
        f"[Passage {number}]\n"
        f"article id: {passage.article_id}\n"
        f"title: {passage.title}\n"
        f"heading: {passage.heading}\n"
        f"last updated: {passage.updated.isoformat()}\n"
        f"text:\n{passage.text}"
    )
