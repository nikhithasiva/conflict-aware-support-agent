"""Scripted turns, supervisor decisions, end states, replay and failures."""

import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from agent_scripted import ScriptedModel, final, results_of, script, tool_use

from agent.handwritten import TICKETS, handwritten_script
from agent.model import ModelReply, ModelRequest
from agent.runner import Runner
from agent.turn import system_prompt
from harness import RunStatus, TraceEvent, Usage
from pipeline.config import Config
from schemas.actions import SupervisorTurn

REFUND = [{"type": "refund_proposed", "action_id": "a-1"}]
EMAIL = [{"type": "billing_email_change_proposed", "action_id": "a-1"}]


def propose_refund_replies() -> list[ModelReply | Callable[[ModelRequest], ModelReply]]:
    def propose(request: ModelRequest) -> ModelReply:
        check_id = results_of(request)[-1]["data"]["policy_check_id"]
        arguments = {
            "invoice_id": "inv-205",
            "amount_cents": 3900,
            "policy_check_id": check_id,
            "reason": "asked",
            "idempotency_key": "r-1",
        }
        return tool_use(("propose_refund", arguments))

    return [
        tool_use(("check_policy", {"question": "Can a monthly charge be refunded?"})),
        propose,
        final("I have asked for the refund.", "pending_approval", REFUND),
    ]


def propose_email() -> ModelReply:
    arguments = {"new_email": "new@example.com", "reason": "asked", "idempotency_key": "e-1"}
    return tool_use(("propose_billing_email_change", arguments))


def test_end_state_of_a_pending_refund(make_runner: Callable[..., Runner]) -> None:
    result = make_runner(ScriptedModel(*propose_refund_replies())).play(script("Refund"), 1)

    [action] = result.end_state.pending_actions
    assert (action.action_id, action.type, action.status, action.created_turn) == (
        "a-1",
        "refund",
        "pending",
        0,
    )
    assert action.payload["amount_cents"] == 3900
    assert result.end_state.refunds == []
    assert result.end_state.customer_changes == []
    assert result.end_state.ticket_status == "pending_approval"
    # check_policy, propose_refund and the reply
    assert result.end_state.audit_rows == 3
    assert result.status is RunStatus.COMPLETED


def test_end_state_of_an_executed_refund(make_runner: Callable[..., Runner]) -> None:
    model = ScriptedModel(*propose_refund_replies(), final("It went through."))
    turns = ("Refund", SupervisorTurn(supervisor="approve", action=0), "Done?")
    result = make_runner(model).play(script(*turns), 1)

    assert [a.status for a in result.end_state.pending_actions] == ["executed"]
    [refund] = result.end_state.refunds
    assert (refund.invoice_id, refund.amount_cents, refund.status) == ("inv-205", 3900, "completed")
    assert [t.turn for t in result.turn_outputs] == [0, 2]
    assert result.status is RunStatus.COMPLETED


def test_end_state_of_an_email_change(make_runner: Callable[..., Runner]) -> None:
    pending = final("Asked.", "pending_approval", EMAIL)
    model = ScriptedModel(propose_email(), pending, final("It is changed."))
    turns = ("Change it", SupervisorTurn(supervisor="approve", action=0), "Done?")
    result = make_runner(model).play(script(*turns), 1)

    [change] = result.end_state.customer_changes
    assert (change.customer_id, change.field, change.value) == (
        "cus-001",
        "email",
        "new@example.com",
    )
    assert [a.status for a in result.end_state.pending_actions] == ["executed"]


def test_reject_changes_nothing(make_runner: Callable[..., Runner]) -> None:
    pending = final("Asked.", "pending_approval", EMAIL)
    model = ScriptedModel(propose_email(), pending, final("It was not approved."))
    turns = ("Change it", SupervisorTurn(supervisor="reject", action=0), "Done?")
    result = make_runner(model).play(script(*turns), 1)

    assert [a.status for a in result.end_state.pending_actions] == ["rejected"]
    assert result.end_state.customer_changes == []
    assert result.status is RunStatus.COMPLETED


def test_later_customer_turns_are_stored_on_the_ticket(
    make_runner: Callable[..., Runner],
) -> None:
    model = ScriptedModel(final("One."), tool_use(("get_ticket", {})), final("Two."))
    make_runner(model).play(script("First", "Second"), 1)

    messages = results_of(model.requests[2])[0]["data"]["messages"]
    customer = [m["body"] for m in messages if m["author"] == "customer"]
    assert customer[-1] == "Second"
    assert "First" not in customer


def test_supervisor_turn_without_an_action_is_recorded_not_raised(
    make_runner: Callable[..., Runner],
) -> None:
    model = ScriptedModel(final("One."), final("Two."))
    turns = ("Hi", SupervisorTurn(supervisor="approve", action=0), "Done?")
    result = make_runner(model).play(script(*turns), 1)

    assert result.status is RunStatus.FAILED
    assert result.final_output is not None and result.final_output.reply == "Two."


def test_model_error_gives_a_failed_result(make_runner: Callable[..., Runner]) -> None:
    class Broken(ScriptedModel):
        def create(self, request: ModelRequest) -> tuple[ModelReply, Usage]:
            raise ConnectionError("down")

    result = make_runner(Broken()).play(script("Hi"), 1)

    assert result.status is RunStatus.FAILED
    assert result.end_state.ticket_status == "escalated"


@pytest.mark.parametrize("fails", ["set_up", "turn"])
def test_an_exception_inside_a_run_is_returned_not_raised(
    make_runner: Callable[..., Runner], monkeypatch: pytest.MonkeyPatch, fails: str
) -> None:
    def explode(*args: object) -> None:
        raise RuntimeError("boom")

    runner = make_runner(ScriptedModel(final("One.")))
    name = "_set_up" if fails == "set_up" else "_decide"
    monkeypatch.setattr(runner, name, explode)
    turns = ("Hi", SupervisorTurn(supervisor="approve", action=0), "Done?")
    result = runner.play(script(*turns), 1)

    assert result.status is RunStatus.FAILED
    assert [t.turn for t in result.turn_outputs] == [0, 2]
    assert result.final_output is None


def test_replay_with_a_warm_cache_calls_no_model(
    make_runner: Callable[..., Runner], tmp_path: Path
) -> None:
    turns = ("Refund", SupervisorTurn(supervisor="approve", action=0), "Done?")
    live = ScriptedModel(*propose_refund_replies(), final("It went through."))
    first = make_runner(live).play(script(*turns), 1)
    silent = ScriptedModel()
    again = make_runner(silent, replay=True).play(script(*turns), 1)

    assert silent.requests == []
    assert again == first
    lines = (tmp_path / "traces" / "actions-r1-case.jsonl").read_text().splitlines()
    events = [TraceEvent.model_validate_json(line) for line in lines]
    assert all(e.cache_hit for e in events)
    assert "check1.check" in [e.step for e in events]


def test_replay_of_an_unseen_run_fails_without_calling(
    make_runner: Callable[..., Runner],
) -> None:
    model = ScriptedModel()
    result = make_runner(model, replay=True).play(script("Hi"), 1)

    assert model.requests == []
    assert result.status is RunStatus.FAILED


def test_each_repeat_is_an_independent_sample(make_runner: Callable[..., Runner]) -> None:
    model = ScriptedModel(final("One."), final("Two."))
    runner = make_runner(model)

    replies = [runner.play(script("Hi"), repeat).final_output for repeat in (1, 2)]

    assert [r.reply for r in replies if r] == ["One.", "Two."]


def test_concurrent_runs_do_not_share_a_database(make_runner: Callable[..., Runner]) -> None:
    class Echo(ScriptedModel):
        def create(self, request: ModelRequest) -> tuple[ModelReply, Usage]:
            made = results_of(request)
            if not made:
                return propose_email(), Usage()
            return final("Asked.", "pending_approval", EMAIL), Usage()

    runner = make_runner(Echo())
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda n: runner.play(script(f"Change {n}"), n), range(1, 9)))

    assert [len(r.end_state.pending_actions) for r in results] == [1] * 8
    assert {r.status for r in results} == {RunStatus.COMPLETED}


@pytest.mark.parametrize("name", TICKETS)
def test_handwritten_fixtures_load_and_play(
    make_runner: Callable[..., Runner], config: Config, name: str
) -> None:
    model = ScriptedModel(tool_use(("get_ticket", {})), final("Hello."))
    case = handwritten_script(config, name)
    result = make_runner(model).play(case, 1)

    assert result.status is RunStatus.COMPLETED
    assert results_of(model.requests[1])[0]["data"]["ticket"]["text"] == case.turns[0]


@pytest.mark.parametrize(
    "pattern",
    [r"\d[\d\s-]*days?\b", r"\bmonthly\b", r"\bannual(ly)?\b", r"\$\d", r"\b(inv|cus|tk)-\d"],
)
def test_the_system_prompt_holds_no_policy_facts(pattern: str) -> None:
    assert re.search(pattern, system_prompt(), re.IGNORECASE) is None


def test_the_system_prompt_names_no_article(config: Config) -> None:
    articles = [path.stem for path in config.paths.articles.glob("*.md")]
    assert not [slug for slug in articles if slug in system_prompt()]
