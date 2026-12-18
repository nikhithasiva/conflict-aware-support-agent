import socket
from collections.abc import Mapping
from pathlib import Path

import pytest

from evalkit.failures import review_failures
from evalkit.gate import GateSpec
from evalkit.metrics import Metric
from evalkit.models import Case
from evalkit.orchestrate import EvalSetup, run_eval
from evalkit.runner import PipelineFactory


def test_full_flow_runs_with_sockets_disabled(
    monkeypatch: pytest.MonkeyPatch,
    cases: list[Case],
    metrics: list[Metric],
    fake_factories: Mapping[str, PipelineFactory],
    tmp_path: Path,
    traces_dir: Path,
) -> None:
    def refuse(*arguments: object, **keywords: object) -> None:
        raise AssertionError("evalkit touched the network")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    setup = EvalSetup(
        metrics=metrics,
        gates=[GateSpec("caught", "agent", "caught", "min", 2)],
        runs_dir=tmp_path / "runs",
        traces_dir=traces_dir,
        split="dev",
        repeats=2,
        concurrency=2,
    )
    outcome = run_eval(fake_factories, cases, setup)
    assert outcome.exit_code == 1
    assert review_failures(tmp_path / "runs", traces_dir)
