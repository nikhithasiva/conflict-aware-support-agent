"""The single file the demo page reads. Its JSON Schema is the whole page contract."""

from datetime import date

from pydantic import StrictInt

from evalkit.models import Report
from harness.models import TraceEvent
from schemas.article import ArticleMeta
from schemas.common import ArticleId, ContractModel, NonEmptyStr
from schemas.conflict import FlaggedPair
from schemas.result import PipelineResult
from schemas.ticket import Ticket


class BundleRun(ContractModel):
    """Every ticket's result for one pipeline in one repeat. Repeat numbering starts at 1."""

    pipeline: NonEmptyStr
    repeat: StrictInt
    results: list[PipelineResult]


class FixListEntry(ContractModel):
    """One article pair flagged as conflicting, aggregated over all repeats.

    `hits` counts flagged (repeat, ticket) occurrences; `ticket_ids` lists the distinct tickets.
    `latest_updated` is the more recent `updated` date of the two articles and breaks ties.
    `is_planted_pair` is true when the pair is a planted contradiction, so wrong flags show up.
    """

    pair: FlaggedPair
    ticket_ids: list[NonEmptyStr]
    hits: StrictInt
    likely_stale: ArticleId | None
    is_planted_pair: bool
    latest_updated: date


class WebBundle(ContractModel):
    """Everything the page renders. `traces` is keyed by trace id."""

    product_name: NonEmptyStr
    tickets: list[Ticket]
    articles: list[ArticleMeta]
    runs: list[BundleRun]
    traces: dict[str, list[TraceEvent]]
    fix_list: list[FixListEntry]
    report: Report
