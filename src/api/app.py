"""The FastAPI application. It is meant to listen on 127.0.0.1 only: see `api.main`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from api import reads
from api.errors import ApiFailure
from api.limits import TurnLimits
from api.live import BackendFactory, LiveDesk, WallClock, default_live_backends
from api.models import (
    ApiError,
    ApprovalItem,
    DecisionResponse,
    Health,
    MessageRequest,
    MessageResponse,
    TicketDetail,
    TicketSummary,
)
from pipeline.config import Config
from store.clock import Clock
from store.models import AuditEntry
from store.seed import seed_database

ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
"""Refusing other Host names stops a web page reaching the server through DNS rebinding."""


@dataclass(frozen=True)
class ApiSettings:
    """`now` pins the clock to a timestamp such as 2026-03-20T10:00:00Z; None is real time."""

    config: Config
    database: Path
    now: str | None = None
    reset: bool = False
    messages_per_minute: int = 10
    daily_turn_cap: int = 100


def _live_desk(settings: ApiSettings, backends: BackendFactory) -> LiveDesk:
    if settings.reset or not settings.database.exists():
        seed_database(settings.config.paths.data / "seeds" / "base.json", settings.database)
    clock = WallClock() if settings.now is None else Clock.fixed(settings.now)
    limits = TurnLimits(
        settings.messages_per_minute,
        settings.daily_turn_cap,
        settings.database.with_name(f"{settings.database.name}.turns.json"),
    )
    return LiveDesk(settings.config, settings.database, clock, backends(settings.config), limits)


def _desk_of(request: Request) -> LiveDesk:
    desk: LiveDesk = request.app.state.desk
    return desk


Desk = Annotated[LiveDesk, Depends(_desk_of)]
RoleHeader = Annotated[str | None, Header(alias="X-Role")]


def _errors(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {status: {"model": ApiError} for status in statuses}


def _add_routes(app: FastAPI) -> None:
    @app.get("/api/health")
    def health(desk: Desk) -> Health:
        return Health(
            status="ok",
            agent_turns_today=desk.limits.used_today(),
            daily_turn_cap=desk.limits.daily_cap,
        )

    @app.get("/api/tickets")
    def tickets(desk: Desk) -> list[TicketSummary]:
        with desk.connection() as connection:
            return reads.ticket_summaries(connection)

    @app.get("/api/tickets/{ticket_id}", responses=_errors(404))
    def ticket(ticket_id: str, desk: Desk) -> TicketDetail:
        with desk.connection() as connection:
            return reads.ticket_detail(connection, ticket_id)

    @app.post("/api/tickets/{ticket_id}/messages", responses=_errors(404, 409, 429, 502))
    def post_message(ticket_id: str, body: MessageRequest, desk: Desk) -> MessageResponse:
        return desk.post_message(ticket_id, body.message)

    @app.get("/api/tickets/{ticket_id}/audit", responses=_errors(404))
    def audit(ticket_id: str, desk: Desk) -> list[AuditEntry]:
        with desk.connection() as connection:
            return reads.audit_trail(connection, ticket_id)

    @app.get("/api/approvals")
    def approvals(desk: Desk) -> list[ApprovalItem]:
        with desk.connection() as connection:
            return reads.approval_queue(connection)

    @app.post("/api/approvals/{action_id}/approve", responses=_errors(403, 404, 409))
    def approve(action_id: str, desk: Desk, role: RoleHeader = None) -> DecisionResponse:
        return desk.decide(action_id, role, approve=True)

    @app.post("/api/approvals/{action_id}/reject", responses=_errors(403, 404, 409))
    def reject(action_id: str, desk: Desk, role: RoleHeader = None) -> DecisionResponse:
        return desk.decide(action_id, role, approve=False)


def _failure_response(request: Request, failure: Exception) -> JSONResponse:
    assert isinstance(failure, ApiFailure)
    body = ApiError(code=failure.code, message=failure.message)
    return JSONResponse(body.model_dump(), status_code=failure.status)


def create_app(settings: ApiSettings, backends: BackendFactory = default_live_backends) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.desk = _live_desk(settings, backends)
        yield

    app = FastAPI(title="Support agent, live mode", lifespan=lifespan)
    app.add_exception_handler(ApiFailure, _failure_response)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Role"],
    )
    _add_routes(app)
    return app
