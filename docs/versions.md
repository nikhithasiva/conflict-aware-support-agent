# Library versions and verified interfaces (Phase 0)

Date read: 2026-12-21, for every row. Versions come from the PyPI JSON API (`https://pypi.org/pypi/<name>/json`) and the npm registry (`https://registry.npmjs.org/<name>/latest`). Code sketches below are written from the pages linked beside them. Anything not confirmed on a fetched page is marked **NOT VERIFIED**.

Nothing was installed. No sketch in this file has been run.

## 1. Versions

| Library | Package | Version chosen | Released | Requires | Pages read |
|---|---|---|---|---|---|
| Anthropic API, Python SDK | `anthropic` (PyPI) | 2.24.0 | 2026-12-21 | Python >=3.10 | [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools), [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls), [Build a tool-using agent](https://platform.claude.com/docs/en/agents-and-tools/tool-use/build-a-tool-using-agent), [Strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use), [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [Structured outputs on later models](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/later-models), [Using a raw JSON schema](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/raw-json-schema), [Create a Message (API reference)](https://platform.claude.com/docs/en/api/messages/create), [Models overview](https://platform.claude.com/docs/en/about-claude/models/overview), [Pricing](https://platform.claude.com/docs/en/about-claude/pricing), [SDK README](https://github.com/anthropics/anthropic-sdk-python/blob/main/README.md) |
| MCP Python SDK | `mcp` (PyPI) | 2.4.0 | 2026-12-18 | Python >=3.11 | SDK docs at tag `v2.4.0`: [README](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/README.md), [Tools](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/servers/tools.md), [Handling errors](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/servers/handling-errors.md), [Running your server](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/run/index.md), [Authorization](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/run/authorization.md), [Testing](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/get-started/testing.md), [Client transports](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/client/transports.md), [Connect to a real host](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/get-started/real-host.md), [What's new in v2](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/whats-new.md). MCP specification, revision 2026-07-28: [Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization), [Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports), [Schema reference](https://modelcontextprotocol.io/specification/2026-07-28/schema) |
| LangGraph | `langgraph` (PyPI) | 1.3.5 | 2026-12-18 | Python >=3.11 | [Graph API overview](https://docs.langchain.com/oss/python/langgraph/graph-api), [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers) |
| LangGraph SQLite checkpointer | `langgraph-checkpoint-sqlite` (PyPI) | 3.2.0 | 2026-12-10 | Python >=3.11 | [Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers), [package README](https://github.com/langchain-ai/langgraph/blob/main/libs/checkpoint-sqlite/README.md) |
| Pinecone Python client | `pinecone` (PyPI) | 11.1.0 | 2026-12-18 | Python >=3.10 | [SDK README](https://github.com/pinecone-io/pinecone-python-client/blob/main/README.md), [Create an index](https://docs.pinecone.io/guides/index-data/create-an-index), [Upsert data](https://docs.pinecone.io/guides/index-data/upsert-data), [Semantic search](https://docs.pinecone.io/guides/search/semantic-search), [Mock the Pinecone API for testing](https://docs.pinecone.io/guides/operations/local-development), [Python SDK overview](https://docs.pinecone.io/reference/sdks/python/overview) |
| Playwright test runner | `@playwright/test` (npm) | 1.66.1 | 2026-12-17 | Node >=20 (npm `engines`) | Docs source at branch `release-1.66`: [Web server](https://github.com/microsoft/playwright/blob/release-1.66/docs/src/test-webserver-js.md) ([site](https://playwright.dev/docs/test-webserver)), [Setting up CI](https://github.com/microsoft/playwright/blob/release-1.66/docs/src/ci-intro.md) ([site](https://playwright.dev/docs/ci-intro)), [Installation](https://github.com/microsoft/playwright/blob/release-1.66/docs/src/intro-js.md) ([site](https://playwright.dev/docs/intro)), [Configuration](https://github.com/microsoft/playwright/blob/release-1.66/docs/src/test-configuration-js.md). Next.js: [Playwright guide](https://github.com/vercel/next.js/blob/canary/docs/01-app/02-guides/testing/playwright.mdx), [Static exports](https://github.com/vercel/next.js/blob/canary/docs/01-app/02-guides/static-exports.mdx) |
| FastAPI | `fastapi` (PyPI) | 0.168.4 | 2026-12-21 | Python >=3.11 | Docs source on `master`: [Lifespan dependencies](https://github.com/fastapi/fastapi/blob/master/docs/en/docs/advanced/lifespan.md) ([site](https://fastapi.tiangolo.com/advanced/lifespan/)), [Testing lifespan dependencies](https://github.com/fastapi/fastapi/blob/master/docs/en/docs/advanced/testing-lifespan.md) |
| `sqlite3` | Python standard library | Python 3.12 (docs for 3.12.16) | n/a | n/a | [sqlite3](https://docs.python.org/3.12/library/sqlite3.html) |

Related versions seen while checking, not chosen here: `langgraph-checkpoint` 4.4.1 (installed with `langgraph`, holds `InMemorySaver`), `langgraph-checkpoint-postgres` 3.3.0, `uvicorn` 0.58.0 (Python >=3.11), `next` 16.5.3 (Node >=20.9.0; `web/package.json` has `^16.5.2`), `pydantic` 2.14.4 (already in `pyproject.toml`).

Compatibility with this project:

- Python 3.12: every Python package above lists 3.12 in its PyPI classifiers or accepts it through `requires_python`. `mcp`, `langgraph` and `fastapi` need 3.11 or later, which the project's `>=3.12,<3.13` satisfies.
- Node 26: the Playwright installation page lists "Node.js: latest 22.x, 24.x or 26.x" under system requirements. The local machine has Node 26.13.1.
- The legacy package `pinecone-client` stopped at 6.0.0 (2025-02-21). The current package name is `pinecone`.
- `anthropic` 2.x and `mcp` 2.x depend on `httpx2`. `pinecone` 11 depends on `httpx`. Both will be installed side by side.
- Sources where the official site was not fetched directly: MCP SDK, Playwright, Next.js and FastAPI pages were read as Markdown from each project's GitHub repository (the source of the published site). The `fastapi.tiangolo.com` site does not serve Markdown, and the old `advanced/events` page no longer exists in the repository; its content is now `advanced/lifespan`.

## 2. Anthropic API (Python SDK `anthropic` 2.24.0)

### Models and prices

From [Models overview](https://platform.claude.com/docs/en/about-claude/models/overview) and [Pricing](https://platform.claude.com/docs/en/about-claude/pricing). Prices are US dollars per million tokens (MTok).

| Model | API id | Input | Output | 5-minute cache write | Cache read | Forced `tool_choice` |
|---|---|---|---|---|---|---|
| Claude Fable 5.2 | `claude-fable-5-2` | 8 | 40 | 10 | 0.20 | Rejected (400) |
| Claude Opus 5.6 | `claude-opus-5-6` | 4 | 20 | 5 | 0.20 | Rejected (400) |
| Claude Sonnet 5.6 | `claude-sonnet-5-6` | 2 | 10 | 2.50 | 0.10 | Rejected (400) |
| Claude Sonnet 5.5 (in `config.toml` today) | `claude-sonnet-5-5` | 2 | 10 | 2.50 | 0.10 | Rejected (400) |
| Claude Haiku 5.5, prompts up to 100,000 tokens | `claude-haiku-5-5` | 0.10 | 0.50 | 0.125 | 0.01 | Accepted |
| Claude Haiku 5.5, prompts over 100,000 tokens | `claude-haiku-5-5` | 0.50 | 2.50 | 0.625 | 0.05 | Accepted |

- The overview page's "Latest models" are Fable 5.2, Opus 5.6, Sonnet 5.6 and Haiku 5.5. It says to start with Claude Opus 5.6 for most workloads. All four have a 1M-token context window and 128K maximum output.
- Model ids are dateless pinned snapshots. Do not add a date suffix.
- Batch API requests cost half the base price.
- Default effort is `high` on Fable 5.2 and `medium` on Opus 5.6, Sonnet 5.6 and Haiku 5.5. Thinking is adaptive and always on for the first three.

### Declaring tools, and the tool-call loop

From [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools), [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) and [Build a tool-using agent](https://platform.claude.com/docs/en/agents-and-tools/tool-use/build-a-tool-using-agent).

```python
import anthropic

client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
tools = [{
    "name": "get_invoice",                      # ^[a-zA-Z0-9_-]{1,128}$
    "description": "Return one invoice with its refunds.",
    "input_schema": {                           # JSON Schema object
        "type": "object",
        "properties": {"invoice_id": {"type": "string"}},
        "required": ["invoice_id"],
    },
}]
messages = [{"role": "user", "content": "..."}]
response = client.messages.create(
    model="claude-sonnet-5-6", max_tokens=1024, tools=tools,
    tool_choice={"type": "auto"}, messages=messages,
)
while response.stop_reason == "tool_use":
    results = [
        {"type": "tool_result", "tool_use_id": block.id, "content": run_tool(block.name, block.input)}
        for block in response.content if block.type == "tool_use"
    ]
    messages.append({"role": "assistant", "content": response.content})  # unchanged
    messages.append({"role": "user", "content": results})                # one result per tool_use
    response = client.messages.create(
        model="claude-sonnet-5-6", max_tokens=1024, tools=tools, messages=messages)
```

- A tool definition has `name`, `description`, `input_schema`, and optional `input_examples`, `strict`, `cache_control`.
- A `tool_use` block has `id`, `name` and `input`. The response's `stop_reason` is `tool_use`.
- A `tool_result` block goes in a `user` message with `tool_use_id`, optional `content` (a string or a list of `text`, `image`, `document` or `search_result` blocks) and optional `is_error`. Send one `tool_result` for every `tool_use` block, including failed calls (`"is_error": true`).
- The assistant's `content` is sent back unchanged, and the same `tools` list is sent on every request.
- `run_tool` above is this project's own dispatcher. It does not come from the SDK.
- The tutorial's requests use `tool_choice={"type": "auto", "disable_parallel_tool_use": True}`. **NOT VERIFIED:** the fetched pages did not state what `disable_parallel_tool_use` guarantees; the loop above handles several `tool_use` blocks in one response either way.

### Forcing a tool

From [Define tools, "Forcing tool use"](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use).

- `tool_choice` has four types: `auto` (the default when tools are given), `any`, `tool` (with `name`) and `none`.
- `{"type": "tool", "name": "..."}` and `{"type": "any"}` return a 400 error on Claude Fable 5.2 and 5.1, Claude Mythos 5.2 and 5.1, Claude Opus 5.6 and 5.5, and Claude Sonnet 5.6 and 5.5, whatever the thinking setting. Other models accept them.
- The documented alternative: leave `tool_choice` as `auto`, ask for the tool in the user message, and check the response for a `tool_use` block because the model may still answer without one. For inputs that must match the schema, set `strict: true` on the tool. For a fixed JSON reply, use structured outputs.

```python
# Accepted on e.g. claude-haiku-5-5; a 400 on the 5.5/5.6 Sonnet and Opus models.
response = client.messages.create(
    model="claude-haiku-5-5", max_tokens=1024, tools=tools,
    tool_choice={"type": "tool", "name": "get_invoice"},
    messages=[{"role": "user", "content": "..."}],
)
```

### Structured output

From [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and [Structured outputs on later models](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/later-models).

```python
from typing import Literal
from pydantic import BaseModel

class ActionReported(BaseModel):
    type: str
    action_id: str

class AgentReply(BaseModel):
    reply: str
    status: Literal["answered", "escalated", "pending_approval"]
    actions_reported: list[ActionReported]

response = client.messages.parse(
    model="claude-sonnet-5-5", max_tokens=1024,
    messages=[{"role": "user", "content": "..."}],
    output_format=AgentReply,          # the SDK sends this as output_config.format
)
if response.stop_reason == "end_turn":
    reply = response.parsed_output     # an AgentReply instance
```

- The schema is sent as `output_config.format`. The old top-level `output_format` request field is deprecated. In the Python SDK a schema dictionary passed as `output_format={...}` raises `TypeError`; a Pydantic model passed to `parse()` still works.
- Parse the output only when `stop_reason` is `end_turn`. A refusal or `max_tokens` can end a response that does not match the schema.
- On Claude 5.5 and earlier models the output is guaranteed to match the schema. On models with a version above 5.5 (Opus 5.6, Sonnet 5.6) the output "might never match your schema" and the response can stop with `stop_reason: "schema_enforcement_failed"`; optional properties may be skipped and missing values may be made up. Keep pydantic validation in this project's own code on every model.
- Structured outputs cannot be combined with citations (400) or with a prefilled assistant message.
- Strict tool use: `"strict": true` on the tool definition, with `"additionalProperties": false` in the schema ([Strict tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use)).
- Without the helper, pass the schema to `messages.create` as `output_config={"format": {"type": "json_schema", "schema": {...}}}`, with `"additionalProperties": False` in the schema ([Using a raw JSON schema](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/raw-json-schema)). The JSON is in the response's text block.

### Token usage and stop reasons

From [Create a Message](https://platform.claude.com/docs/en/api/messages/create).

- The response's `usage` object has `input_tokens`, `output_tokens`, `cache_creation_input_tokens` (number or null), `cache_read_input_tokens` (number or null) and `output_tokens_details`.
- `stop_reason` values: `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal`, `model_context_window_exceeded`. The later-models page adds `schema_enforcement_failed`.
- Cost per call for this project's traces: `input_tokens × input price + output_tokens × output price`, plus the cache columns at their own prices.
- **NOT VERIFIED:** Python attribute access (`response.usage.input_tokens`) was not shown on a fetched page; the API reference lists field names only. It matches the SDK reference bundled with Claude Code (cached 2026-11-03).
- **NOT VERIFIED:** what changed between `anthropic` 1.x and 2.x. No changelog was read. The fetched pages use `client.messages.create` and `client.messages.parse` as shown above, and the SDK README's example uses `claude-opus-5-6`.

## 3. MCP Python SDK (`mcp` 2.4.0)

### Server, tools, input schemas, annotations

From [Tools](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/servers/tools.md), [Handling errors](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/servers/handling-errors.md) and [What's new in v2](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/whats-new.md).

```python
from typing import Annotated
from pydantic import BaseModel, Field
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

mcp = MCPServer("Support", instructions="Call check_policy before propose_refund.")

class RefundProposal(BaseModel):
    ticket_id: str
    invoice_id: str
    amount_cents: int = Field(gt=0)
    policy_check_id: str
    idempotency_key: str

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def get_invoice(ticket_id: str, invoice_id: Annotated[str, Field(description="Invoice id")]) -> dict:
    """One invoice with its refunds."""
    return {"id": invoice_id}

@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True))
def propose_refund(proposal: RefundProposal) -> dict:
    """Create a pending refund for a person to approve."""
    if proposal.amount_cents > 4900:
        raise ToolError("Amount exceeds the invoice balance.")  # result has is_error=True
    return {"action_id": "a-12", "status": "pending"}
```

- The high-level class is `MCPServer`, imported from `mcp.server`. In v1 it was `FastMCP` from `mcp.server.fastmcp`; that name is gone in v2.
- `@mcp.tool()` takes the tool name from the function name and the description from the docstring. `name=`, `description=`, `title=` and `annotations=` can be passed to the decorator.
- The input schema is generated from the type hints with Pydantic (JSON Schema 2020-12). A default value makes an argument optional. `Annotated[..., Field(...)]` adds descriptions and bounds, `Literal[...]` gives an enum, and a Pydantic model parameter is nested in the schema and arrives as a validated instance. Invalid arguments are rejected before the function runs and returned to the model as a tool error.
- Annotations in Python are the snake_case fields of `mcp.types.ToolAnnotations`: `read_only_hint`, `destructive_hint`, `idempotent_hint`, `open_world_hint`. On the wire ([schema reference](https://modelcontextprotocol.io/specification/2026-07-28/schema)) they are `readOnlyHint` (default false), `destructiveHint` (default true), `idempotentHint` (default false), `openWorldHint`, plus `title`. `destructiveHint` and `idempotentHint` have meaning only when `readOnlyHint` is false.
- Annotations are hints. The SDK docs say "They are hints, not security", and the specification says clients must treat them as untrusted unless the server is trusted. The rules in spec section 5.3 must stay in server code.
- Errors: raise `ToolError` for a failure the model should read (the result has `is_error=True`). Raise `MCPError` to fail the whole request with a JSON-RPC error. Returning an error string is wrong because the result then has `is_error=False`.
- `def` tools run in a thread; `async def` tools are awaited.
- **NOT VERIFIED:** the import path of `MCPError`, and the constructor arguments beyond those shown.

### Transports

From [Running your server](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/run/index.md) and [MCP transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports).

```python
if __name__ == "__main__":
    mcp.run()                                             # stdio, the default
    # mcp.run(transport="streamable-http", port=3001)     # serves http://127.0.0.1:3001/mcp
```

- `mcp.run()` blocks. With no argument the transport is `stdio`. Keep it under `if __name__ == "__main__":` because tools and tests import the file.
- Over stdio, stdout is the wire. Use `logging` (stderr) for output, not `print`.
- Streamable HTTP options are arguments to `run()`, not to `MCPServer(...)`: `host` (default `127.0.0.1`), `port` (default 8000), `streamable_http_path` (default `/mcp`), `json_response`, `stateless_http`.
- The specification's standard transports are stdio and Streamable HTTP. `transport="sse"` still exists in the SDK but the docs say it was superseded in protocol revision 2025-03-26 and not to build on it.
- Command line (needs the `mcp[cli]` extra): `uv run mcp dev server.py` opens the MCP Inspector; `uv run mcp run server.py --transport streamable-http`.
- Claude Code: `claude mcp add <name> -- <launch command>`, then `/mcp` in a session ([Connect to a real host](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/get-started/real-host.md)).

### Client and tests

From [Client transports](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/client/transports.md) and [Testing](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/get-started/testing.md).

```python
from mcp import Client, StdioServerParameters

server = StdioServerParameters(command="uv", args=["run", "server.py"])

async def main() -> None:
    async with Client(server) as client:                  # spawns the subprocess
        tools = (await client.list_tools()).tools         # .name, .description, .input_schema
        result = await client.call_tool("get_invoice", {"ticket_id": "t-1", "invoice_id": "i-1"})
        print(result.is_error, result.content, result.structured_content)

# In a test: no subprocess and no port.
#   async with Client(mcp, raise_exceptions=True) as client: ...
```

- `Client(x)` takes a URL string (Streamable HTTP), a `StdioServerParameters` (subprocess), a transport, or the server object itself (in memory, for tests). The docs' test example uses `pytest` with the `anyio` marker.
- The in-memory client and stdio both skip the HTTP layer, so authorization is not exercised by them.

### Authorization (for WP19)

Where it lives: the specification page is [Authorization, revision 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization), with sub-pages for authorization server discovery and client registration. The SDK's server side is [Authorization](https://github.com/modelcontextprotocol/python-sdk/blob/v2.4.0/docs/run/authorization.md); the client side is `docs/client/oauth.md` in the same repository (not read).

```python
from pydantic import AnyHttpUrl
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings

RESOURCE = "http://127.0.0.1:8000/mcp"

class GrantTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        return lookup_live_grant(token)      # project code: None when unknown or revoked

mcp = MCPServer(
    "Support",
    token_verifier=GrantTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl("https://auth.example.com"),
        resource_server_url=AnyHttpUrl(RESOURCE),
        required_scopes=["tickets:read"],
        validate_token_resource=True,
    ),
)
```

What the specification requires of a server:

- Authorization is optional, and applies to HTTP transports. A stdio server should not use it and takes credentials from the environment.
- The MCP server is an OAuth 2.1 resource server. It must publish OAuth 2.0 Protected Resource Metadata (RFC 9728), which names its authorization server.
- It must validate the access token on every request and must check that the token was issued for this server as audience (clients send the RFC 8707 `resource` parameter). It must not accept or pass on other tokens.
- Tokens arrive in the `Authorization: Bearer` header, never in the query string.
- Status codes: 401 for a missing, invalid or expired token; 403 for insufficient scope; 400 for a malformed request.
- Clients get a client id through Client ID Metadata Documents, pre-registration or Dynamic Client Registration.

What the SDK does and does not do:

- `token_verifier=` and `auth=` must be passed together. `get_access_token()` inside a handler returns the caller's `AccessToken` (`client_id`, `scopes`, `subject`, `expires_at`, `claims`), or `None` over stdio and in memory.
- The SDK serves `/.well-known/oauth-protected-resource/mcp` and answers an unauthenticated request with 401 and a `WWW-Authenticate` header pointing to it. A token without a required scope gets 403.
- The SDK does not provide a login page, a consent screen or token issuing. Those belong to a separate authorization server. The repository's `examples/servers/simple-auth/` has a small authorization server plus a resource server.
- `auth_server_provider=` embeds an authorization server in the MCP server. The docs say it predates the separation the specification is built on and "New servers should not reach for it."
- **NOT VERIFIED:** the authorization server discovery and client registration sub-pages, the SDK's OAuth client page, and the `simple-auth` example were not read.

## 4. LangGraph (`langgraph` 1.3.5, `langgraph-checkpoint-sqlite` 3.2.0)

### Nodes and conditional edges

From [Graph API overview](https://docs.langchain.com/oss/python/langgraph/graph-api).

```python
from typing_extensions import TypedDict
from langgraph.graph import END, START, StateGraph

class State(TypedDict):
    question: str
    verdict: str
    reply: str

def check(state: State) -> dict:
    return {"verdict": "consistent"}          # a node returns a partial state update

def route(state: State) -> str:
    return state["verdict"]                   # the routing function reads the state

builder = StateGraph(State)
builder.add_node("check", check)
builder.add_node("answer", lambda s: {"reply": "..."})
builder.add_node("escalate", lambda s: {"reply": "holding reply"})
builder.add_edge(START, "check")
builder.add_conditional_edges(
    "check", route, {"consistent": "answer", "conflict": "escalate", "no_coverage": "escalate"})
builder.add_edge("answer", END)
builder.add_edge("escalate", END)
graph = builder.compile()
```

- A node is a sync or async function that takes `state` (and optionally `config`, `runtime`) and returns an update.
- `add_conditional_edges(source, routing_function, mapping)`: without the mapping, the function's return value is the next node's name. It may return `END` or a list of names.
- For one node, use either static edges or dynamic routing (conditional edges or `Command`), not both.
- A node can instead return `Command(goto=..., update=...)` from `langgraph.types` to route and update together.

### Pause for a person, resume, and checkpointing

From [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers) and the [SQLite checkpointer README](https://github.com/langchain-ai/langgraph/blob/main/libs/checkpoint-sqlite/README.md).

```python
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command, interrupt

def approval(state: State) -> dict:
    decision = interrupt({"action_id": state["action_id"]})   # payload must be JSON-serializable
    return {"approved": decision}                             # runs after resume

checkpointer = SqliteSaver(sqlite3.connect("checkpoints.db"))
graph = builder.compile(checkpointer=checkpointer)

config = {"configurable": {"thread_id": "ticket-42"}}
result = graph.invoke({"question": "..."}, config=config, version="v2")
print(result.interrupts)          # (Interrupt(value={...}),) ; result.value is the state

# Later, possibly in a new process with the same database file and thread_id:
final = graph.invoke(Command(resume=True), config=config, version="v2")
```

- `interrupt(value)` pauses inside a node. It needs a checkpointer and a `thread_id` in the config. Resume by invoking again with `Command(resume=value)` and the same `thread_id`; the value becomes the return value of `interrupt()`.
- With `version="v2"`, `invoke` returns a `GraphOutput` with `.value` and `.interrupts`. Without it, interrupts are under `result["__interrupt__"]`.
- On resume the node runs again from its first line, so code before `interrupt()` is repeated. Side effects before it must be idempotent, or go after it or in a separate node. Do not wrap `interrupt()` in `try/except`.
- When approval lives in an external system (here, the `pending_actions` table): submit the job in one node and checkpoint its id, interrupt in a separate node, and on resume read the job's status from that system. Treat the resume value as a signal that the operator returned, not as the decision.
- Checkpointer packages: `langgraph-checkpoint` (base interface and `InMemorySaver`, installed with `langgraph`), `langgraph-checkpoint-sqlite` (`SqliteSaver`, `AsyncSqliteSaver`; installed separately), `langgraph-checkpoint-postgres` (`PostgresSaver`, `AsyncPostgresSaver`; installed separately). `InMemorySaver` loses its checkpoints when the process restarts, so WP15 needs `SqliteSaver`.
- The README also shows `with SqliteSaver.from_conn_string(":memory:") as checkpointer:` and the async form `AsyncSqliteSaver.from_conn_string(...)` from `langgraph.checkpoint.sqlite.aio`.
- The README advises setting `LANGGRAPH_STRICT_MSGPACK=true`, or passing `allowed_msgpack_modules`, to restrict what a checkpoint can deserialize.
- **NOT VERIFIED:** whether `sqlite3.connect(..., check_same_thread=False)` is needed for `SqliteSaver`, and the call that renders the graph diagram for the README (WP14).

## 5. Pinecone (`pinecone` 11.1.0)

From the [SDK README](https://github.com/pinecone-io/pinecone-python-client/blob/main/README.md), [Create an index](https://docs.pinecone.io/guides/index-data/create-an-index), [Upsert data](https://docs.pinecone.io/guides/index-data/upsert-data) and [Semantic search](https://docs.pinecone.io/guides/search/semantic-search).

```python
from pinecone import DenseVectorQuery, Pinecone

pc = Pinecone()                      # reads PINECONE_API_KEY
pc.indexes.create(                   # blocks until the index is ready
    name="passages",
    schema={"fields": {"embedding": {"type": "dense_vector", "dimension": 384, "metric": "cosine"}}},
    deployment={"deployment_type": "managed", "cloud": "aws", "region": "us-east-1"},
)
index = pc.index("passages")         # or pc.index(host="INDEX_HOST")

index.documents.upsert(
    namespace="dev",
    documents=[{"_id": "p-001", "embedding": [0.1] * 384, "article_id": "a-1", "text": "..."}],
)
results = index.documents.search(
    namespace="dev", top_k=6,
    score_by=[DenseVectorQuery(field="embedding", values=[0.1] * 384)],
    include_fields=["article_id", "text"],
)
for doc in results.matches:
    print(doc.id, doc.score, doc["text"])
```

- The current package is `pinecone`. An index now declares a schema, which makes it a "document index" read and written through `index.documents`. Each document needs `_id`; other keys are schema fields or metadata.
- `pc.indexes.create(name=..., schema=..., deployment=...)` replaced `spec=`/`dimension=` in version 10. `SchemaBuilder().add_dense_vector_field(name=..., dimension=..., metric="cosine").build()` is the builder form.
- The README says indexes created the deprecated way (top-level `dimension=`/`metric=`) use `index.upsert` / `index.query`. New indexes use `index.documents.upsert` / `index.documents.search`.
- Upserts apply asynchronously: "a document may not be visible to the next search immediately." A read-after-write test must wait or poll.
- The search guide writes the query clause as a dictionary, `{"type": "dense_vector", "fields": ["embedding"], "values": [...]}`, while the README uses `DenseVectorQuery(field=..., values=...)`. Both are documented. Try the README's typed form first, since it sits at the SDK's own repository.
- Upserting by `_id` overwrites, which suits WP21's "upsert by passage id".
- 384 above is the dimension of this project's `BAAI/bge-small-en-v1.5` embeddings. **NOT VERIFIED** against a fetched page; confirm from the embedding model before creating the index.
- **NOT VERIFIED:** which clouds and regions a free plan allows, batch size limits, and whether a search score for `metric="cosine"` equals the numpy cosine similarity closely enough to give the same ordering.

### Local or emulator option for tests

From [Mock the Pinecone API for testing](https://docs.pinecone.io/guides/operations/local-development).

- Pinecone Local, the in-memory emulator, reached end of life on 2026-10-07.
- The documented replacement is a mock built from Pinecone's OpenAPI specs with Prism in Docker: control plane on port 5080, data plane on 5081. Connect with `Pinecone(api_key="test-key", host="http://localhost:5080")` and `pc.index(host="http://localhost:5081")`.
- The mock stores nothing. Every call returns the canned example from the spec. It can check that requests are valid and that errors are handled. It cannot test a write followed by a read, or search results. The page says to run those tests against a separate project in a real Pinecone account.

## 6. Playwright (`@playwright/test` 1.66.1)

From [Web server](https://playwright.dev/docs/test-webserver), [Configuration](https://github.com/microsoft/playwright/blob/release-1.66/docs/src/test-configuration-js.md), [Setting up CI](https://playwright.dev/docs/ci-intro) and [Installation](https://playwright.dev/docs/intro).

```ts
// e2e/playwright.config.ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: 'tests',
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: 'html',
  use: { baseURL: 'http://localhost:3000', trace: 'on-first-retry' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { name: 'Page', command: '<serve the built page>', url: 'http://localhost:3000',
      reuseExistingServer: !process.env.CI, timeout: 120 * 1000 },
    { name: 'Backend', command: '<start FastAPI on a seeded database>', url: 'http://localhost:8000',
      reuseExistingServer: !process.env.CI, timeout: 120 * 1000 },
  ],
});
```

- `webServer` takes one object or an array. Each entry has `command`, `url` (ready when it returns 2xx, 3xx, 400, 401, 402 or 403), `reuseExistingServer`, `timeout` (default 60000 ms), `cwd`, `env`, `name`, `stdout`, `stderr`, `gracefulShutdown`. `port` is deprecated in favour of `url`.
- With `use.baseURL` set, tests call `page.goto('/')`.
- pnpm commands from the installation page: `pnpm create playwright`, `pnpm install --save-dev @playwright/test@latest`, `pnpm exec playwright install --with-deps`, `pnpm exec playwright test`.
- The [Next.js guide](https://nextjs.org/docs/app/guides/testing/playwright) recommends testing the production build, started by `webServer`. Its examples use `npm run start` and, for `output: 'standalone'`, `node .next/standalone/server.js`.
- This project's `web/next.config.ts` sets `output: "export"`. The [static exports page](https://nextjs.org/docs/app/guides/static-exports) says `next build` writes an `out` folder that "can be deployed and hosted on any web server that can serve HTML/CSS/JS static assets."
- **NOT VERIFIED:** the command that serves `web/out` for the tests. No fetched page names one. Pick a static file server in WP18 and check that it honours `NEXT_PUBLIC_BASE_PATH`.

GitHub Actions workflow from the CI page (it uses npm):

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v6
    - uses: actions/setup-node@v6
      with:
        node-version: lts/*
    - name: Install dependencies
      run: npm ci
    - name: Install Playwright Browsers
      run: npx playwright install --with-deps
    - name: Run Playwright tests
      run: npx playwright test
    - uses: actions/upload-artifact@v5
      if: ${{ !cancelled() }}
      with:
        name: playwright-report
        path: playwright-report/
        retention-days: 30
```

- The page advises setting `globalTimeout` in the config instead of a job-level `timeout-minutes`, so a report is still produced.
- **NOT VERIFIED:** the pnpm form of this workflow (the pnpm set-up action and `pnpm install --frozen-lockfile`). The fetched page shows npm only. The two Playwright steps become `pnpm exec playwright install --with-deps` and `pnpm exec playwright test`, which are verified.

## 7. FastAPI (`fastapi` 0.168.4)

From [Lifespan dependencies](https://fastapi.tiangolo.com/advanced/lifespan/) and [Testing lifespan dependencies](https://github.com/fastapi/fastapi/blob/master/docs/en/docs/advanced/testing-lifespan.md), read from the `master` branch.

```python
import sqlite3
from collections.abc import Iterator
from typing import Annotated
from fastapi import Depends, FastAPI

def database() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect("support.db", check_same_thread=False)   # runs once at startup
    yield conn
    conn.close()                                                    # runs at shutdown

DbDep = Annotated[sqlite3.Connection, Depends(database, scope="lifespan")]
app = FastAPI()

@app.get("/pending-actions")
def pending_actions(db: DbDep) -> list[dict]:
    return []
```

- Recommended form: a lifespan dependency, `Depends(fn, scope="lifespan")`. The function runs once at startup; with `yield`, the code after it runs at shutdown.
- For a start-up task with no value: `FastAPI(dependencies=[Depends(create_tables, scope="lifespan")])`.
- Also supported: `FastAPI(lifespan=handler)` where `handler` is an `@asynccontextmanager` function taking `app` and yielding once.
- `@app.on_event("startup")` and `@app.on_event("shutdown")` are deprecated, and are skipped when a `lifespan` handler is passed.
- Tests: make requests inside `with TestClient(app) as client:`. Entering the block runs start-up. Set `app.dependency_overrides[...]` before entering it.
- A mounted sub-application has its own lifespan.
- **NOT VERIFIED:** `check_same_thread=False` in the sketch is this project's choice and was not on a fetched FastAPI page. The docs were read from `master`, not from a `0.168.4` tag.

## 8. `sqlite3` (Python 3.12 standard library)

From [sqlite3](https://docs.python.org/3.12/library/sqlite3.html).

```python
import sqlite3

def fresh_copy(seed_path: str, scenario_path: str) -> sqlite3.Connection:
    src = sqlite3.connect(seed_path)
    dst = sqlite3.connect(scenario_path)     # or ":memory:" for a transient copy
    with dst:
        src.backup(dst)                      # pages=-1: the whole database in one step
    src.close()
    return dst
```

- `Connection.backup(target, *, pages=-1, progress=None, name='main', sleep=0.250)` copies a database into another connection and "works even if the database is being accessed by other clients". The docs show a copy into `:memory:`.
- `Connection.serialize()` returns the database as `bytes`, and `Connection.deserialize(data)` reopens a connection as an in-memory database from those bytes (both added in 3.11, and available only if the underlying SQLite library has the API). Serializing the seed once and deserializing per scenario is another route to a fresh copy.
- `Connection.autocommit` was added in 3.12. Its default is `LEGACY_TRANSACTION_CONTROL`; the docs recommend `autocommit=False` (PEP 249 behaviour, use `commit()` and `rollback()`).
- **NOT VERIFIED:** copying the seed file with `shutil.copyfile` is not described on the sqlite3 page. It works only when no connection has the seed open with uncommitted changes; `backup()` has no such condition.

## 9. Where the spec and the documentation disagree

The spec describes designs and names few exact calls, so most points below are places where a different approach is needed, not wrong call names.

1. **Section 3 (Anthropic row, "how a tool can be forced") and section 5.4.** The documentation says forced tool use (`tool_choice` of type `tool` or `any`) returns a 400 error on Claude Opus 5.6 and 5.5, Claude Sonnet 5.6 and 5.5, and Claude Fable 5.2 and 5.1. `config.toml` names `claude-sonnet-5-5`. Correction: do not design any step around a forced tool call. Use `tool_choice: auto`, name the tool in the prompt, check for the `tool_use` block in code, set `strict: true` on tools, and get the final reply of section 5.4 through structured outputs (`client.messages.parse` with a Pydantic model). Forcing remains possible on Claude Haiku 5.5.

2. **Section 5.4 ("The agent's final output is structured") and section 12 ("Structured outputs").** On models with a version above 5.5 (Opus 5.6, Sonnet 5.6) the documentation says structured output is not guaranteed to match the schema and a response can stop with `schema_enforcement_failed`. Correction: keep pydantic validation and the run harness's retry-once rule on the final reply for every model, and treat `schema_enforcement_failed`, `refusal` and `max_tokens` as failed validations. On Sonnet 5.5 the guarantee holds.

3. **Section 3 (MCP row) and section 5.2 ("marked read-only or not").** The annotations exist. The Python names are `ToolAnnotations(read_only_hint=..., destructive_hint=..., idempotent_hint=..., open_world_hint=...)`; the wire names are `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`. Two details the spec does not state: `destructiveHint` defaults to true for any tool that is not read-only, so the write tools (`reply_to_ticket`, `escalate_ticket`, `add_internal_note`, `propose_*`) should set `destructive_hint=False` explicitly, since they only add rows; and annotations are hints that clients may ignore, so they give no protection. Section 5.3 already puts the rules in code, which is correct.

4. **Section 3 (MCP row, "stdio and HTTP transports") and WP19 ("Serve the MCP server over HTTP").** "HTTP" means Streamable HTTP: `mcp.run(transport="streamable-http")`, endpoint `/mcp`. The SSE transport is superseded and should not be used. Also, the high-level server class is now `MCPServer` (`from mcp.server import MCPServer`); `FastMCP` from version 1 no longer exists, so older examples do not run on `mcp` 2.x.

5. **WP19 (section 8), "protect it with OAuth sign-in ... a consent screen ... a `grants` table".** The MCP authorization specification and the SDK make the MCP server a resource server only: it verifies tokens and publishes RFC 9728 metadata. The SDK has no login page, consent screen or token issuing, and its embedded authorization server (`auth_server_provider=`) is discouraged for new servers. Correction: WP19 needs two parts. (a) A small separate authorization server in this repository, which owns sign-in, the consent screen, the `grants` table, hashed token storage, and client registration. (b) The MCP server with a `TokenVerifier` and `AuthSettings`, with `validate_token_resource=True`. For "the next call after revocation fails", the verifier must look the token up in the `grants` table (or call the authorization server) on every request and return `None` for a revoked grant, which yields a 401; a self-validating token checked only by signature would keep working until it expires. This last sentence is a design inference, not a statement from the documentation. One day may be too little for both parts.

6. **WP16 (section 7), "Add a Pinecone implementation ... both back ends return the same top passages", and section 13's open question.** Two points. (a) The Pinecone interface is different from the classic "create index with a dimension, upsert vectors, query": new indexes declare a schema and are used through `index.documents.upsert` and `index.documents.search`. (b) Pinecone Local reached end of life on 2026-10-07, and the documented mock stores no data, so the "same top passages" check cannot run offline or in CI. It needs a real Pinecone project and API key, and must allow for upserts becoming visible after a delay. The spec's plan to keep numpy as the default for CI still holds. For section 13: if a keyless run of WP16 is wanted, choose a local vector store instead; Pinecone offers no local option that returns real search results.

7. **WP18 (section 7), "the tests run in CI against a built page with a seeded database", and section 10 (`pnpm --dir e2e test`).** The page is built with `output: "export"`, so there is no Next.js server to start; the Next.js guide's `webServer` examples (`npm run start`, the standalone server) do not apply. Correction: the Playwright config needs a `webServer` array with two entries, one static file server for `web/out` and one for the FastAPI backend on a seeded database (needed by the "approve a pending refund in live mode" test). The static page must be able to reach the backend in that test, which the public static build does not do today; WP10 has to define how live mode is switched on. The documented CI workflow uses npm; this project uses pnpm, so the install steps must be adapted.

8. **WP15 (section 7), "a pause-for-a-person step with saved state".** No contradiction, but three constraints from the documentation shape the design. The node containing `interrupt()` runs again from its start on resume, so inserting the `pending_actions` row must happen in an earlier node or be idempotent (the idempotency key of section 5.3 covers this). The decision should be read from `pending_actions` after resume, not taken from the resume value. Surviving a process restart requires the separately installed `langgraph-checkpoint-sqlite`; the built-in `InMemorySaver` does not persist.

9. **Section 5.5 (FastAPI backend).** No contradiction. Note for WP10: `@app.on_event("startup")` is deprecated; use a lifespan dependency or `FastAPI(lifespan=...)`.

10. **Section 4.10 ("Model ids live in config").** No contradiction. `config.toml` has `claude-sonnet-5-5`, which is still served at the same price as `claude-sonnet-5-6`. The current models are one step newer (Opus 5.6, Sonnet 5.6). Changing the id after the Phase 1 test runs would change the results, so leave it unless a new baseline is planned.

No disagreement was found for: the tool-result message shape (section 3, Anthropic row), pydantic input schemas for MCP tools (section 5.2), stdio as the local transport (section 5.2), LangGraph nodes and conditional edges (WP14), or the SQLite "fresh copy per scenario" design (section 5.1).

## 10. Items marked NOT VERIFIED

| Item | Reason |
|---|---|
| Python attribute access `response.usage.input_tokens` | The API reference lists field names only |
| Changes between `anthropic` 1.x and 2.x | No changelog read |
| Exact effect of `disable_parallel_tool_use` | Seen in the tutorial's code; its description was not read |
| `MCPError` import path | Shown only by reference to an unfetched snippet file |
| MCP authorization sub-pages (server discovery, client registration), SDK OAuth client page, `simple-auth` example | Not read; needed before WP19 |
| `check_same_thread=False` for `SqliteSaver` and for the FastAPI connection | Not on a fetched page |
| LangGraph call that draws the graph diagram | Not on a fetched page |
| Embedding dimension 384 for `BAAI/bge-small-en-v1.5` | Not on a fetched page |
| Pinecone free-plan regions, batch limits, and whether its cosine scores order passages the same as numpy | Not on a fetched page; the ordering needs a live test |
| Command that serves `web/out` for Playwright | No fetched page names one for a static export |
| pnpm form of the GitHub Actions workflow | The Playwright CI page shows npm only |
| FastAPI docs matching tag `0.168.4` exactly | Read from the `master` branch on the release date |
| Copying the seed database with `shutil.copyfile` | Not described on the sqlite3 page |
| Every code sketch in this file | Written from the documentation; none was executed |
