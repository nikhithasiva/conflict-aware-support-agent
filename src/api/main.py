"""Command `api`: serve live mode on 127.0.0.1."""

import argparse
import logging
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from api.app import ApiSettings, create_app
from pipeline.config import REPOSITORY_ROOT, load_config
from store.clock import parse_timestamp

HOST = "127.0.0.1"
DEFAULT_DATABASE = REPOSITORY_ROOT / "var" / "live.db"


def _timestamp(value: str) -> str:
    try:
        parse_timestamp(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
    return value


def _positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="api",
        description="Live mode and the approval queue, on this machine only. Each customer "
        "message runs the agent and costs an API call.",
    )
    parser.add_argument("--port", type=_positive, default=8000)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--now", type=_timestamp, help="pin the clock, e.g. 2026-03-20T10:00:00Z")
    parser.add_argument("--reset", action="store_true", help="rebuild the database from the seed")
    parser.add_argument("--daily-cap", type=_positive, default=100, help="agent turns per day")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = parse_arguments(argv)
    logging.basicConfig(level=logging.INFO)
    settings = ApiSettings(
        config=load_config(),
        database=arguments.database,
        now=arguments.now,
        reset=arguments.reset,
        daily_turn_cap=arguments.daily_cap,
    )
    uvicorn.run(create_app(settings), host=HOST, port=arguments.port)
    return 0
