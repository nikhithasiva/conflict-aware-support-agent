# ruff: noqa: ANN401 - the client and scripted model come from fixtures loaded by path
"""Live mode over HTTP, with no network and no real model."""

from datetime import date
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from api.errors import ApiFailure
from api.limits import TurnLimits
from api.main import parse_arguments

TICKET = "tk-002"
"""Priya Raman, annual plan paid 2 March; the ticket is dated 20 March."""
MESSAGES = f"/api/tickets/{TICKET}/messages"
SUPERVISOR = {"X-Role": "supervisor"}


def refund_turn(scripted: ModuleType) -> list[Any]:
    def propose(request: Any) -> Any:
        check_id = scripted.results_of(request)[-1]["data"]["policy_check_id"]
        arguments = {
            "invoice_id": "inv-204",
            "amount_cents": 46800,
            "policy_check_id": check_id,
            "reason": "Inside the window.",
            "idempotency_key": "refund-1",
        }
        return scripted.tool_use(("propose_refund", arguments))

    question = "Can an annual payment be refunded after 18 days?"
    return [
        scripted.tool_use(("get_ticket", {})),
        scripted.tool_use(("check_policy", {"question": question})),
        propose,
        scripted.final(
            "A teammate has to approve the refund.",
            "pending_approval",
            [{"type": "refund_proposed", "action_id": "a-1"}],
        ),
    ]


def audit_tools(client: Any) -> list[tuple[str, str, str]]:
    rows = client.get(f"/api/tickets/{TICKET}/audit").json()
    return [(row["tool"], row["role"], row["result_status"]) for row in rows]


def test_a_refund_goes_pending_then_executed_on_approval_with_audit_rows(
    make_client: Any, scripted: ModuleType
) -> None:
    with make_client(scripted.ScriptedModel(*refund_turn(scripted))) as client:
        sent = client.post(MESSAGES, json={"message": "Please refund it."}).json()

        assert [call["tool"] for call in sent["tool_calls"]] == [
            "get_ticket",
            "check_policy",
            "propose_refund",
        ]
        assert all(call["ok"] for call in sent["tool_calls"])
        assert sent["output"]["status"] == "pending_approval"
        assert sent["ticket"]["pending_actions"][0]["status"] == "pending"
        assert ("propose_refund", "agent", "ok") in audit_tools(client)

        [queued] = client.get("/api/approvals").json()
        assert queued["customer"]["name"] == "Priya Raman"
        assert queued["action"]["payload"]["amount_cents"] == 46800
        assert queued["policy_check"]["verdict"] == "consistent"
        assert queued["policy_check"]["claims"][0]["quote"]

        decided = client.post("/api/approvals/a-1/approve", headers=SUPERVISOR)

        assert decided.status_code == 200
        assert decided.json()["status"] == "executed"
        assert decided.json()["refund_id"]
        assert client.get("/api/approvals").json() == []
        detail = client.get(f"/api/tickets/{TICKET}").json()
        assert detail["pending_actions"][0]["status"] == "executed"
        trail = audit_tools(client)
        assert ("approve_action", "supervisor", "ok") in trail
        assert ("execute_action", "supervisor", "ok") in trail
        assert trail.index(("propose_refund", "agent", "ok")) < trail.index(
            ("execute_action", "supervisor", "ok")
        )
        again = client.post("/api/approvals/a-1/approve", headers=SUPERVISOR)
        assert (again.status_code, again.json()["code"]) == (409, "already_decided")


def test_rejecting_changes_nothing_but_the_action(make_client: Any, scripted: ModuleType) -> None:
    with make_client(scripted.ScriptedModel(*refund_turn(scripted))) as client:
        client.post(MESSAGES, json={"message": "Please refund it."})

        decided = client.post("/api/approvals/a-1/reject", headers=SUPERVISOR)

        assert decided.json() == {"action_id": "a-1", "status": "rejected", "refund_id": None}
        tools = [tool for tool, _, _ in audit_tools(client)]
        assert "reject_action" in tools and "execute_action" not in tools


@pytest.mark.parametrize("headers", [{}, {"X-Role": "agent"}, {"X-Role": "Supervisor"}])
def test_only_a_supervisor_can_decide(
    make_client: Any, scripted: ModuleType, headers: dict[str, str]
) -> None:
    with make_client(scripted.ScriptedModel(*refund_turn(scripted))) as client:
        client.post(MESSAGES, json={"message": "Please refund it."})
        before = audit_tools(client)

        refused = client.post("/api/approvals/a-1/approve", headers=headers)

        assert refused.status_code == 403
        assert refused.json()["code"] == "forbidden"
        assert audit_tools(client) == [*before, ("approve_action", "agent", "forbidden")]
        detail = client.get(f"/api/tickets/{TICKET}").json()
        assert detail["pending_actions"][0]["status"] == "pending"


def test_tickets_are_listed_with_customer_and_status(
    make_client: Any, scripted: ModuleType
) -> None:
    with make_client(scripted.ScriptedModel()) as client:
        tickets = {ticket["id"]: ticket for ticket in client.get("/api/tickets").json()}

        assert tickets[TICKET]["customer_name"] == "Priya Raman"
        assert tickets[TICKET]["status"] == "open"
        detail = client.get("/api/tickets/tk-003").json()
        assert [message["author"] for message in detail["messages"]] == ["agent", "customer"]
        assert client.get("/api/health").json()["agent_turns_today"] == 0


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/tickets/tk-999"),
        ("get", "/api/tickets/tk-999/audit"),
        ("post", "/api/tickets/tk-999/messages"),
    ],
)
def test_an_unknown_ticket_is_404_and_costs_no_turn(
    make_client: Any, scripted: ModuleType, method: str, path: str
) -> None:
    with make_client(scripted.ScriptedModel()) as client:
        body = {"json": {"message": "Hello"}} if method == "post" else {}
        response = client.request(method, path, **body)

        assert (response.status_code, response.json()["code"]) == (404, "not_found")
        assert client.get("/api/health").json()["agent_turns_today"] == 0


@pytest.mark.parametrize(
    ("limits", "code"),
    [
        ({"messages_per_minute": 1}, "rate_limited"),
        ({"daily_turn_cap": 1}, "daily_cap_reached"),
    ],
)
def test_turn_limits_give_429_without_running_the_agent(
    make_client: Any, scripted: ModuleType, limits: dict[str, int], code: str
) -> None:
    model = scripted.ScriptedModel(scripted.final("Hello."))
    with make_client(model, **limits) as client:
        assert client.post(MESSAGES, json={"message": "Hi"}).status_code == 200

        refused = client.post(MESSAGES, json={"message": "Hi again"})

        assert (refused.status_code, refused.json()["code"]) == (429, code)
        assert len(model.requests) == 1
        bodies = [m["body"] for m in client.get(f"/api/tickets/{TICKET}").json()["messages"]]
        assert "Hi again" not in bodies


def test_the_daily_count_survives_a_restart_and_resets_next_day(tmp_path: Path) -> None:
    counter = tmp_path / "turns.json"
    TurnLimits(10, 1, counter, today=lambda: date(2026, 1, 1)).take()

    with pytest.raises(ApiFailure):
        TurnLimits(10, 1, counter, today=lambda: date(2026, 1, 1)).take()
    TurnLimits(10, 1, counter, today=lambda: date(2026, 1, 2)).take()


def test_the_minute_window_slides(tmp_path: Path) -> None:
    moments = iter([0.0, 30.0, 60.0])
    limits = TurnLimits(1, 100, tmp_path / "turns.json", monotonic=lambda: next(moments))
    limits.take()
    with pytest.raises(ApiFailure):
        limits.take()
    limits.take()


def test_a_failing_model_leaves_an_escalated_ticket(make_client: Any, scripted: ModuleType) -> None:
    def broken(request: Any) -> Any:
        raise RuntimeError("the API is down")

    with make_client(scripted.ScriptedModel(broken)) as client:
        sent = client.post(MESSAGES, json={"message": "Hi"}).json()

        assert sent["run_status"] != "completed"
        assert sent["output"]["status"] == "escalated"


@pytest.mark.parametrize("body", [{"message": ""}, {"message": "   "}, {}])
def test_an_empty_message_is_refused(
    make_client: Any, scripted: ModuleType, body: dict[str, str]
) -> None:
    with make_client(scripted.ScriptedModel()) as client:
        assert client.post(MESSAGES, json=body).status_code == 422


def test_a_plain_text_post_cannot_start_a_turn(make_client: Any, scripted: ModuleType) -> None:
    """A browser sends this without a preflight, so it must not be read as JSON."""
    model = scripted.ScriptedModel()
    with make_client(model) as client:
        response = client.post(
            MESSAGES, content='{"message": "Hi"}', headers={"Content-Type": "text/plain"}
        )

        assert response.status_code == 422
        assert model.requests == []


def test_cors_allows_only_the_local_page(make_client: Any, scripted: ModuleType) -> None:
    with make_client(scripted.ScriptedModel()) as client:
        allowed = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
        other = client.get("/api/health", headers={"Origin": "https://example.com"})

        assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert "access-control-allow-origin" not in other.headers


def test_another_host_name_is_refused(make_client: Any, scripted: ModuleType) -> None:
    with make_client(scripted.ScriptedModel()) as client:
        response = client.get("/api/health", headers={"Host": "attacker.example"})

        assert response.status_code == 400


def test_reset_rebuilds_the_database(make_client: Any, scripted: ModuleType) -> None:
    def statuses(client: Any) -> str:
        return str(client.get(f"/api/tickets/{TICKET}").json()["ticket"]["status"])

    with make_client(scripted.ScriptedModel(*refund_turn(scripted))) as client:
        client.post(MESSAGES, json={"message": "Please refund it."})
    with make_client(scripted.ScriptedModel()) as client:
        assert statuses(client) == "pending_approval"
    with make_client(scripted.ScriptedModel(), reset=True) as client:
        assert statuses(client) == "open"


def test_a_bad_clock_argument_is_refused() -> None:
    with pytest.raises(SystemExit):
        parse_arguments(["--now", "yesterday"])
