"""Command `export-web`: gather the finished test-split runs into the files the demo page reads.

`bundle.json` holds the answer pipelines; `actions.json` (see `export_actions`) the acting agent.
"""

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path

from evalkit.models import Report
from evalkit.results import read_results
from evalkit.runner import RunRecord
from evalkit.traces import trace_path
from harness.models import TraceEvent
from pipeline.config import REPOSITORY_ROOT, Config, load_config
from pipeline.corpus import load_corpus
from pipeline.dataset import load_contradictions, load_split_tickets
from pipeline.export_actions import export_actions
from pipeline.metrics import AGENT_PIPELINE
from schemas.article import Article, ArticleMeta
from schemas.bundle import BundleRun, FixListEntry, WebBundle
from schemas.conflict import Contradiction, FlaggedPair
from schemas.result import PipelineResult

DEFAULT_BUNDLE_PATH = REPOSITORY_ROOT / "web" / "public" / "data" / "bundle.json"
REPORT_FILENAME = "report.json"

PairKey = tuple[str, str]


def build_fix_list(
    results: Iterable[PipelineResult],
    articles: Sequence[Article],
    contradictions: Iterable[Contradiction],
) -> list[FixListEntry]:
    """Aggregate the flagged pairs of the given results (all repeats of one pipeline).

    `hits` counts flagged (repeat, ticket) occurrences. Sorted by hits, then by the more recent
    article date, both descending; remaining ties by article ids so the order is stable.
    """
    updated = {article.id: article.updated for article in articles}
    planted = {_pair_key(contradiction.pair) for contradiction in contradictions}
    hits: Counter[PairKey] = Counter()
    ticket_ids: dict[PairKey, set[str]] = defaultdict(set)
    stale_votes: dict[PairKey, Counter[str]] = defaultdict(Counter)
    for result in results:
        if result.flagged_pair is None:
            continue
        key = _pair_key(result.flagged_pair)
        hits[key] += 1
        ticket_ids[key].add(result.ticket_id)
        stale = _likely_stale(result)
        if stale is not None:
            stale_votes[key][stale] += 1
    entries = [
        FixListEntry(
            pair=FlaggedPair(article_a=key[0], article_b=key[1]),
            ticket_ids=sorted(ticket_ids[key]),
            hits=count,
            likely_stale=_most_common(stale_votes[key]),
            is_planted_pair=key in planted,
            latest_updated=max(updated[key[0]], updated[key[1]]),
        )
        for key, count in hits.items()
    ]
    return sorted(
        entries,
        key=lambda entry: (
            -entry.hits,
            -entry.latest_updated.toordinal(),
            entry.pair.article_a,
            entry.pair.article_b,
        ),
    )


def _pair_key(pair: FlaggedPair) -> PairKey:
    return (pair.article_a, pair.article_b)


def _likely_stale(result: PipelineResult) -> str | None:
    conflict = result.check.conflict if result.check is not None else None
    return conflict.likely_stale if conflict is not None else None


def _most_common(votes: Counter[str]) -> str | None:
    if not votes:
        return None
    return min(votes, key=lambda article_id: (-votes[article_id], article_id))


def build_bundle_runs(records: Sequence[RunRecord]) -> list[BundleRun]:
    """One `BundleRun` per (pipeline, repeat), results in the order they were recorded."""
    grouped: dict[tuple[str, int], list[PipelineResult]] = defaultdict(list)
    for record in records:
        if record.trace_id is None:
            raise ValueError(
                f"{record.pipeline} r{record.repeat} {record.case_id}: the run raised and has "
                "no result; fix it and run the evaluation again before exporting"
            )
        grouped[(record.pipeline, record.repeat)].append(
            PipelineResult.model_validate(record.result)
        )
    return [
        BundleRun(pipeline=pipeline, repeat=repeat, results=results)
        for (pipeline, repeat), results in sorted(grouped.items())
    ]


def read_traces(traces_dir: Path, runs: Iterable[BundleRun]) -> dict[str, list[TraceEvent]]:
    """The trace of every result, keyed by trace id."""
    traces: dict[str, list[TraceEvent]] = {}
    for run in runs:
        for result in run.results:
            path = trace_path(traces_dir, result.trace_id)
            lines = path.read_text(encoding="utf-8").splitlines()
            traces[result.trace_id] = [
                TraceEvent.model_validate_json(line) for line in lines if line.strip()
            ]
    return traces


def build_bundle(config: Config) -> WebBundle:
    """The web bundle for the completed test-split run found under `config.paths.runs`."""
    runs_dir = config.paths.runs_for("test")
    report = Report.model_validate_json((runs_dir / REPORT_FILENAME).read_text(encoding="utf-8"))
    if report.split != "test":
        raise ValueError(f"{runs_dir / REPORT_FILENAME} is a {report.split} report, not test")
    articles = load_corpus(config.paths.articles)
    contradictions = load_contradictions(config.paths.conflicts)
    runs = build_bundle_runs(read_results(runs_dir))
    return WebBundle(
        product_name=config.product.name,
        tickets=load_split_tickets(config, "test"),
        articles=[_meta(article) for article in articles],
        runs=runs,
        traces=read_traces(config.paths.traces_for("test"), runs),
        fix_list=build_fix_list(_agent_results(runs), articles, contradictions.values()),
        report=report,
    )


def _agent_results(runs: Iterable[BundleRun]) -> list[PipelineResult]:
    return [result for run in runs if run.pipeline == AGENT_PIPELINE for result in run.results]


def _meta(article: Article) -> ArticleMeta:
    return ArticleMeta(
        id=article.id, title=article.title, category=article.category, updated=article.updated
    )


def write_bundle(bundle: WebBundle, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = bundle.model_dump(mode="json")
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def export_web(config: Config, output: Path = DEFAULT_BUNDLE_PATH) -> Path:
    write_bundle(build_bundle(config), output)
    return output


def main() -> int:
    config = load_config()
    print(f"wrote {export_web(config)}")
    print(f"wrote {export_actions(config)}")
    return 0
