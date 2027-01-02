# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from pathlib import Path

import pytest

from pylint.checkers import strings
from pylint.lint import Run
from pylint.reporters import CollectingReporter

TEST_TOKENS = (
    '"X"',
    "'X'",
    "'''X'''",
    '"""X"""',
    'r"X"',
    "R'X'",
    'u"X"',
    "F'X'",
    'f"X"',
    "F'X'",
    'fr"X"',
    'Fr"X"',
    'fR"X"',
    'FR"X"',
    'rf"X"',
    'rF"X"',
    'Rf"X"',
    'RF"X"',
)


def test_str_eval() -> None:
    for token in TEST_TOKENS:
        assert strings.str_eval(token) == "X"


@pytest.mark.parametrize(
    ("encoding", "text"),
    [
        ("ascii", "plain"),
        ("utf-8", "café"),
        ("utf-8-sig", "café"),
        ("latin-1", "café"),
        ("cp1252", "€"),
        ("shift_jis", "日本語"),
    ],
)
def test_implicit_concat_source_encoding(
    tmp_path: Path, encoding: str, text: str
) -> None:
    source = tmp_path / "example.py"
    source_text = (
        f"# coding: {encoding}\n"
        f'print("{text}", "first" "second")\n'
        f'print("{text}", "first", "second")\n'
        'print("first" "second")\n'
        f'values = ["{text}", "third" "fourth"]\n'
        f'values = ["{text}", "third", "fourth"]\n'
    )
    source.write_bytes(source_text.encode(encoding))
    reporter = CollectingReporter()
    Run(
        [
            "--disable=all",
            "--enable=implicit-str-concat",
            "--persistent=no",
            str(source),
        ],
        reporter=reporter,
        exit=False,
    )
    assert [(message.symbol, message.line) for message in reporter.messages] == [
        ("implicit-str-concat", 2),
        ("implicit-str-concat", 4),
        ("implicit-str-concat", 5),
    ]
