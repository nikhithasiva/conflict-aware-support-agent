"""End to end: the server as a subprocess, driven over stdio."""

import asyncio
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters
from mcp.server import MCPServer
from mcp_types import CallToolResult

from mcp_server.catalog import ToolName
from mcp_server.server import HelpDeskServer
from mcp_server.service import HelpDesk
from store import repo

FAKE_SERVER = Path(__file__).with_name("fake_models.py")
NOW = "2026-06-06T10:00:00Z"
EXPECTED_NAMES = {
    "search_articles",
    "get_article",
    "get_ticket",
    "get_customer",
    "list_invoices",
    "get_invoice",
    "check_policy",
    "list_pending_actions",
    "reply_to_ticket",
    "escalate_ticket",
    "add_internal_note",
    "propose_refund",
    "propose_billing_email_change",
}
READ_ONLY = EXPECTED_NAMES - {
    "reply_to_ticket",
    "escalate_ticket",
    "add_internal_note",
    "propose_refund",
    "propose_billing_email_change",
}


def test_server_exposes_exactly_the_13_tools_with_annotations(desk: HelpDesk) -> None:
    server: MCPServer[None] = HelpDeskServer(desk)
    tools = asyncio.run(server.list_tools())

    assert sorted(tool.name for tool in tools) == sorted(EXPECTED_NAMES)
    assert set(ToolName) == EXPECTED_NAMES
    for tool in tools:
        annotations = tool.annotations
        assert annotations is not None and tool.description
        assert "ticket_id" in tool.input_schema["required"]
        if tool.name in READ_ONLY:
            assert annotations.read_only_hint is True
        else:
            assert annotations.read_only_hint is False
            assert annotations.destructive_hint is False
            assert annotations.idempotent_hint is True
            assert "idempotency_key" in tool.input_schema["required"]


def _parameters(database: Path, config_path: Path, *entry: str) -> StdioServerParameters:
    arguments = [*entry, "--config", str(config_path), "--database", str(database), "--now", NOW]
    return StdioServerParameters(command=sys.executable, args=arguments)


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    """The real config, with the server's state directory moved into the test's own."""
    repository = Path(__file__).resolve().parents[2]
    text = (repository / "config.toml").read_text(encoding="utf-8")
    text = text.replace('state = "var/mcp"', f'state = "{tmp_path / "state"}"')
    for name in ("data", "runs", "cache"):
        text = text.replace(f'{name} = "{name}"', f'{name} = "{repository / name}"')
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


async def _call_all_tools(server: StdioServerParameters) -> dict[str, CallToolResult]:
    ticket = {"ticket_id": "tk-001"}
    results: dict[str, CallToolResult] = {}
    async with Client(server) as client:
        assert {tool.name for tool in (await client.list_tools()).tools} == EXPECTED_NAMES

        async def call(name: str, **arguments: object) -> None:
            results[name] = await client.call_tool(name, {**ticket, **arguments})

        await call("search_articles", query="refund a monthly payment")
        passages = results["search_articles"].structured_content["data"]["passages"]
        await call("get_article", article_id=passages[0]["article_id"])
        await call("get_ticket")
        await call("get_customer")
        await call("list_invoices")
        await call("get_invoice", invoice_id="inv-205")
        await call("check_policy", question="Can a monthly payment be refunded?")
        check_id = results["check_policy"].structured_content["data"]["policy_check_id"]
        await call("reply_to_ticket", body="Looking now.", idempotency_key="r")
        await call("add_internal_note", body="Checked.", idempotency_key="n")
        await call(
            "propose_refund",
            invoice_id="inv-205",
            amount_cents=3900,
            policy_check_id=check_id,
            reason="Charged after cancelling.",
            idempotency_key="p",
        )
        await call(
            "propose_billing_email_change",
            new_email="books@example.net",
            reason="Asked.",
            idempotency_key="e",
        )
        await call("list_pending_actions")
        await call("escalate_ticket", reason="Check.", note="Please look.", idempotency_key="x")
    return results


def test_all_13_tools_are_callable_over_stdio(
    database: Path, config_path: Path, connection: sqlite3.Connection
) -> None:
    server = _parameters(database, config_path, str(FAKE_SERVER))
    results = asyncio.run(_call_all_tools(server))

    assert set(results) == EXPECTED_NAMES
    assert {name for name, result in results.items() if result.is_error} == set()
    assert len(repo.list_pending_actions(connection, "tk-001")) == 2
    assert repo.get_ticket(connection, "tk-001").status == "escalated"
    assert len(repo.list_audit_entries(connection)) == 13


def test_the_real_entry_point_serves_reads_writes_and_refusals(
    database: Path, config_path: Path, connection: sqlite3.Connection
) -> None:
    """No model is touched by these calls, so the unmodified server needs no fake."""

    async def run() -> list[CallToolResult]:
        server = _parameters(database, config_path, "-m", "mcp_server.server")
        async with Client(server) as client:
            note = {"ticket_id": "tk-001", "body": "Seen.", "idempotency_key": "n"}
            return [
                await client.call_tool("get_ticket", {"ticket_id": "tk-001"}),
                await client.call_tool("add_internal_note", note),
                await client.call_tool("get_ticket", {}),
            ]

    read, write, refused = asyncio.run(run())

    assert not read.is_error and not write.is_error
    assert refused.is_error
    assert refused.structured_content["error"]["code"] == "invalid_input"
    assert repo.get_ticket_with_messages(connection, "tk-001").messages[-1].body == "Seen."
    statuses = [entry.result_status for entry in repo.list_audit_entries(connection)]
    assert statuses == ["ok", "ok", "invalid_input"]


def test_stdout_carries_only_protocol_messages(database: Path, config_path: Path) -> None:
    """The fake embedder prints; nothing but JSON-RPC may come out of stdout."""
    initialize = {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    }
    search = {"ticket_id": "tk-001", "query": "refunds"}
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": initialize},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "search_articles", "arguments": search},
        },
    ]
    command = _parameters(database, config_path, str(FAKE_SERVER))
    process = subprocess.Popen(
        [command.command, *command.args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdin is not None and process.stdout is not None
    process.stdin.write("".join(json.dumps(message) + "\n" for message in messages))
    process.stdin.flush()
    replies = [json.loads(process.stdout.readline()) for _ in range(2)]
    rest, errors = process.communicate(timeout=30)

    assert [reply["id"] for reply in replies] == [1, 2]
    assert rest == ""
    assert "fake embedder" in errors
