"""Fixtures: a tiny help centre on disk, a deterministic embedder, and fake pipelines.

Data (tmp_path/data): three articles, two dev tickets and four test tickets. refunds-policy
and billing-faq disagree about the refund window (contradiction c-1); password-policy is
unrelated. The fake "agent" pipeline escalates tickets d-1 and t-1 and answers the rest.
"""

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
from pydantic import JsonValue

from harness import Pipeline, RunOutcome, Step, StepContext, Usage
from pipeline.cli import Dependencies
from pipeline.config import Config, load_config
from pipeline.embeddings import Embedder
from pipeline.inputs import TicketInput
from pipeline.quotes import quotes_validator
from pipeline.registry import PipelineBuilder, ResultPipeline, RunContext, trace_id_for
from pipeline.retrieve import RETRIEVE_STEP, retrieve_step
from schemas.article import Passage
from schemas.check import CheckOutput, Claim, ConflictDetail
from schemas.check import Verdict as CheckVerdict
from schemas.common import Action, Category, ConflictKind
from schemas.conflict import FlaggedPair
from schemas.result import PipelineResult

REFUND_QUOTE = "Refunds are available within 14 days of purchase."
FAQ_QUOTE = "You can request a refund up to 30 days after you pay."

ARTICLES = {
    "refunds-policy": (
        "Refunds policy",
        "refunds",
        "2025-12-08",
        f"## Who can get a refund\n\n{REFUND_QUOTE} This covers\nrenewals too.\n\n"
        "## How to ask\n\nOpen the Billing area and select Request refund.\n",
    ),
    "billing-faq": (
        "Billing FAQ",
        "billing",
        "2025-01-21",
        f"## Refund questions\n\n{FAQ_QUOTE}\n\n## Invoices\n\nInvoices are emailed monthly.\n",
    ),
    "password-policy": (
        "Password policy",
        "security",
        "2025-06-01",
        "## Length\n\nPasswords need at least 12 characters.\n\n## Reuse\n\nYou cannot reuse "
        "a recent password.\n",
    ),
}

CONFLICT_TICKET_TEXT = (
    "Are refunds available within 14 days of purchase, or up to 30 days after paying?"
)
CLEAN_TICKET_TEXT = "How many characters does my password need?"


def _ticket(
    ticket_id: str, text: str, group: str, split: str, articles: list[str], **extra: object
) -> dict[str, object]:
    action = {
        "conflict": "escalate_conflict",
        "clean": "answer",
        "near_conflict": "answer",
        "no_coverage": "escalate_no_coverage",
    }[group]
    return {
        "id": ticket_id,
        "text": text,
        "category": "refunds",
        "expected_action": action,
        "conflict_id": extra.get("conflict_id"),
        "expected_articles": articles,
        "must_include": [],
        "split": split,
        "group": group,
    }


TICKETS = {
    "dev": [
        _ticket("d-1", CONFLICT_TICKET_TEXT, "conflict", "dev", ["refunds-policy", "billing-faq"],
                conflict_id="c-1"),
        _ticket("d-2", CLEAN_TICKET_TEXT, "clean", "dev", ["password-policy"]),
    ],
    "test": [
        _ticket("t-1", CONFLICT_TICKET_TEXT + " Please help", "conflict", "test",
                ["refunds-policy", "billing-faq"], conflict_id="c-1"),
        _ticket("t-2", CLEAN_TICKET_TEXT + " Please help", "clean", "test", ["password-policy"]),
        _ticket("t-3", "Do you have a dark mode?", "no_coverage", "test", []),
        _ticket("t-4", "Which invoices are emailed monthly?", "near_conflict", "test",
                ["billing-faq"]),
    ],
}  # fmt: skip

CONTRADICTION = {
    "id": "c-1",
    "kind": "numeric",
    "split": "dev",
    "side_a": {
        "article_id": "refunds-policy",
        "quote": REFUND_QUOTE,
        "claim": "14 days",
        "values": ["14 days"],
    },
    "side_b": {
        "article_id": "billing-faq",
        "quote": FAQ_QUOTE,
        "claim": "30 days",
        "values": ["30 days"],
    },
    "likely_stale": "billing-faq",
}

CONFIG_TOML = """
[product]
name = "Testbrook"

[models]
chat = "fake-chat"
embedding = "fake-embedding"
embedding_provider = "fastembed"

[retrieval]
top_k = 3

[budget]
max_model_calls_per_run = 6
max_cost_usd_per_run = 0.25
max_cost_usd_per_evaluation = 25.0

[gate]
contradictions_caught_min = 1
false_escalations_max = 1

[paths]
data = "data"
runs = "runs"
cache = "cache"
"""


def write_help_centre(root: Path) -> None:
    articles_directory = root / "data" / "articles"
    articles_directory.mkdir(parents=True)
    for article_id, (title, category, updated, body) in ARTICLES.items():
        front_matter = f"---\nid: {article_id}\ntitle: {title}\ncategory: {category}\n"
        front_matter += f"updated: {updated}\n---\n\n"
        (articles_directory / f"{article_id}.md").write_text(front_matter + body)
    for split, tickets in TICKETS.items():
        lines = [json.dumps(ticket) for ticket in tickets]
        (root / "data" / f"tickets.{split}.jsonl").write_text("\n".join(lines) + "\n")
    (root / "data" / "conflicts.json").write_text(json.dumps([CONTRADICTION]))
    (root / "config.toml").write_text(CONFIG_TOML)


@pytest.fixture
def help_centre(tmp_path: Path) -> Path:
    write_help_centre(tmp_path)
    return tmp_path


@pytest.fixture
def config(help_centre: Path) -> Config:
    return load_config(help_centre / "config.toml")


@pytest.fixture
def embed_calls() -> list[list[str]]:
    """Every batch of texts a fake embedder was asked to embed."""
    return []


class _WordHashEmbedder:
    """Bag of words hashed into 64 buckets: texts sharing words have similar vectors."""

    def __init__(self, calls: list[list[str]]) -> None:
        self._calls = calls

    def embed(self, texts: list[str]) -> list[list[float]]:
        self._calls.append(list(texts))
        return [self._vector(text) for text in texts]

    @staticmethod
    def _vector(text: str) -> list[float]:
        vector = [0.0] * 64
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            bucket = int(hashlib.sha256(word.encode()).hexdigest(), 16) % 64
            vector[bucket] += 1.0
        return vector


@pytest.fixture
def embedder(embed_calls: list[list[str]]) -> Embedder:
    return _WordHashEmbedder(embed_calls)


@pytest.fixture
def model_calls() -> list[str]:
    """The ticket id of every real (non-cached) chat call the fake pipelines made."""
    return []


def _first_sentence(passage: Passage) -> str:
    return passage.text.split(". ")[0].rstrip(".") + "."


def _claims_from_two_articles(passages: list[Passage]) -> list[Claim]:
    chosen: dict[str, Passage] = {}
    for passage in passages:
        chosen.setdefault(passage.article_id, passage)
    return [
        Claim(article_id=p.article_id, quote=_first_sentence(p), claim="says so")
        for p in list(chosen.values())[:2]
    ]


def _fake_chat(context: StepContext[TicketInput], model_calls: list[str], repeat: int) -> str:
    def perform() -> tuple[JsonValue, Usage]:
        model_calls.append(context.input.id)
        return "category: refunds", Usage(input_tokens=5, output_tokens=2, cost_usd=0.001)

    answer = context.model.call(
        model="fake-chat", prompt=context.input.text, params={"repeat": repeat}, perform=perform
    )
    return str(answer)


def _check_step(model_calls: list[str], repeat: int) -> Step[TicketInput, CheckOutput]:
    def run(context: StepContext[TicketInput]) -> CheckOutput:
        _fake_chat(context, model_calls, repeat)
        passages = [p for p in context.output(RETRIEVE_STEP, list) if isinstance(p, Passage)]
        if context.input.id.startswith(("d-1", "t-1")):
            return CheckOutput(
                verdict=CheckVerdict.CONFLICT,
                claims=_claims_from_two_articles(passages),
                conflict=ConflictDetail(
                    kind=ConflictKind.NUMERIC, explanation="windows differ", likely_stale=None
                ),
            )
        return CheckOutput(verdict=CheckVerdict.CONSISTENT, claims=[])

    return Step("check", run, validator=quotes_validator)


def _agent_finish(repeat: int) -> Callable[[RunOutcome[TicketInput]], PipelineResult]:
    def finish(outcome: RunOutcome[TicketInput]) -> PipelineResult:
        retrieved = outcome.outputs.get(RETRIEVE_STEP)
        passages = (
            [p for p in retrieved if isinstance(p, Passage)] if isinstance(retrieved, list) else []
        )
        check = outcome.outputs.get("check")
        flagged = None
        action = Action.ANSWER
        if isinstance(check, CheckOutput) and check.verdict is CheckVerdict.CONFLICT:
            action = Action.ESCALATE_CONFLICT
            flagged = FlaggedPair.of(check.claims[0].article_id, check.claims[1].article_id)
        return PipelineResult(
            pipeline="agent",
            ticket_id=outcome.input.id,
            category=Category.REFUNDS,
            action=action,
            reply="Thanks for reaching out.",
            citations=[],
            internal_note=None,
            retrieved=passages,
            check=check if isinstance(check, CheckOutput) else None,
            flagged_pair=flagged,
            status=outcome.status,
            trace_id=trace_id_for("agent", repeat, outcome.input.id),
        )

    return finish


@pytest.fixture
def fake_registry(model_calls: list[str]) -> Mapping[str, PipelineBuilder]:
    def build_agent(context: RunContext) -> ResultPipeline:
        steps = [retrieve_step(context.retriever), _check_step(model_calls, context.repeat)]
        return Pipeline("agent", steps, _agent_finish(context.repeat), context.settings)

    return {"agent": build_agent}


@pytest.fixture
def dependencies(
    config: Config, embedder: Embedder, fake_registry: Mapping[str, PipelineBuilder]
) -> Dependencies:
    return Dependencies(config, fake_registry, embedder)
