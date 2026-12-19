import pytest

from pipeline.cli import build_parser, main


def test_parser_accepts_documented_commands() -> None:
    parser = build_parser()
    args = parser.parse_args(["--split", "test", "--repeats", "3"])
    assert (args.split, args.repeats, args.command) == ("test", 3, None)
    args = parser.parse_args(["--replay", "--gate"])
    assert args.replay and args.gate
    assert parser.parse_args(["failures"]).command == "failures"


def test_parser_rejects_unknown_split() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--split", "validation"])


def test_help_exits_zero() -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    assert exit_info.value.code == 0
