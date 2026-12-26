"""Command `mcp-server`: the help-desk tools over MCP stdio.

Stdout carries only protocol messages: logs go to stderr, and the SDK points file descriptor 1
at stderr while it serves, so stray prints and progress bars cannot reach the wire.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import anyio
from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from mcp_types import CallToolResult, TextContent, Tool, ToolAnnotations

from mcp_server.catalog import TOOL_SPECS, ToolKind, ToolSpec
from mcp_server.clock import Clock, SystemClock
from mcp_server.service import HelpDesk
from mcp_server.wiring import BackendFactory, build_help_desk, default_backends
from pipeline.config import DEFAULT_CONFIG_PATH, load_config
from store.clock import Clock as FixedClock

SERVER_NAME = "tallybrook-helpdesk"
INSTRUCTIONS = (
    "Help-desk tools for Tallybrook. Every call names the ticket you are working on. Run "
    "check_policy before propose_refund. The propose_ tools only ask a person for approval."
)


def annotations_for(spec: ToolSpec) -> ToolAnnotations:
    """Hints only; the rules are enforced by `HelpDesk`. Writes add rows and take a key."""
    if spec.kind is ToolKind.READ:
        return ToolAnnotations(read_only_hint=True)
    return ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True)


class HelpDeskServer(MCPServer[None]):
    """Publishes each tool's pydantic schema and hands the raw arguments to the help desk.

    The SDK's own argument validation is bypassed on purpose: it would refuse a bad call before
    the help desk could audit it.
    """

    def __init__(self, help_desk: HelpDesk) -> None:
        super().__init__(SERVER_NAME, instructions=INSTRUCTIONS)
        self._help_desk = help_desk

    async def list_tools(self) -> list[Tool]:
        return [
            Tool(
                name=spec.name,
                description=spec.description,
                input_schema=spec.request_type.model_json_schema(),
                annotations=annotations_for(spec),
            )
            for spec in TOOL_SPECS.values()
        ]

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Context[None, Any] | None = None
    ) -> CallToolResult:
        result = await anyio.to_thread.run_sync(self._help_desk.call, name, arguments)
        payload = result.payload()
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(payload))],
            structured_content=payload,
            is_error=not result.ok,
        )


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="mcp-server", description="Serve the help-desk tools.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--database", type=Path, help="default: [store] database in config.toml")
    parser.add_argument("--now", type=FixedClock.fixed, help="pin the clock: 2026-03-20T10:00:00Z")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None, *, backends: BackendFactory = default_backends) -> int:
    arguments = _parse_arguments(argv)
    config = load_config(arguments.config)
    database: Path = arguments.database or config.store.database
    if not database.is_file():
        print(f"mcp-server: no database at {database}; run `uv run seed-db`", file=sys.stderr)
        return 1
    clock: Clock = arguments.now or SystemClock()
    help_desk = build_help_desk(config, database, clock, backends(config))
    HelpDeskServer(help_desk).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
