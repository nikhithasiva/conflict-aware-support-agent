"""Command `evals`. The only module that wires harness, evalkit and the pipelines together."""

import argparse
import sys
from collections.abc import Sequence


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evals", description="Run both pipelines over a dataset split and score them."
    )
    parser.add_argument(
        "--split", choices=("dev", "test"), default="test", help="dataset split (default: test)"
    )
    parser.add_argument(
        "--repeats", type=int, default=None, metavar="N", help="runs per pipeline and ticket"
    )
    parser.add_argument(
        "--replay", action="store_true", help="score from the cache; no model calls, no API key"
    )
    parser.add_argument(
        "--gate", action="store_true", help="exit non-zero when a metric crosses its threshold"
    )
    subcommands = parser.add_subparsers(dest="command")
    subcommands.add_parser("failures", help="print each failed case with its trace")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)
    print("evals: not implemented (WP3, WP4, WP6)", file=sys.stderr)
    return 2
