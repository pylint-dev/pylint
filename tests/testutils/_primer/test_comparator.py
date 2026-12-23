# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from pathlib import Path
from typing import cast

import pytest
from pytest_remaster import (
    CaseData,
    Comparison,
    GoldenMaster,
    discover_test_cases,
    json_normalizer,
    json_serializer,
)

from pylint.reporters.json_reporter import JSONMessage
from pylint.testutils._primer.comparator import (
    ChangedMessage,
    Comparator,
    _caret_hint,
    _is_same_subject,
    _is_symbol_rename,
    format_fix,
    format_span,
    message_diff,
)

CASES_PATH = Path(__file__).parent / "cases"
# The expected files are written on one line.
JSON_COMPARISON = Comparison(normalizers=[json_normalizer])


def _msg(**overrides: object) -> JSONMessage:
    base: dict[str, object] = {
        "type": "warning",
        "module": "m",
        "obj": "",
        "line": 1,
        "column": 0,
        "endLine": 1,
        "endColumn": 5,
        "path": "m.py",
        "symbol": "s",
        "message": "msg",
        "messageId": "W0000",
        "confidence": "UNDEFINED",
        "absolutePath": "m.py",
    }
    base.update(overrides)
    return cast(JSONMessage, base)


def _summarize(comparator: Comparator) -> list[dict[str, str | int]]:
    return [
        {
            "package": package,
            "missing": len(missing["messages"]),
            "new": len(new["messages"]),
            "changed": len(changed),
        }
        for package, missing, new, changed in comparator
    ]


@pytest.mark.parametrize("case", discover_test_cases(CASES_PATH))
def test_comparator(case: CaseData, golden_master: GoldenMaster) -> None:
    """Test Comparator with each fixture directory."""
    comparator = Comparator.from_json(case.input / "main.json", case.input / "pr.json")
    golden_master.check(
        lambda: _summarize(comparator),
        case.input / "expected_comparator.json",
        serializer=json_serializer(),
        comparison=JSON_COMPARISON,
    )


def test_format_span_without_end_position() -> None:
    """Messages missing endLine/endColumn fall back to a start-only span."""
    assert (
        format_span(_msg(line=42, column=7, endLine=None, endColumn=None)) == "`42:7`"
    )


def test_format_span_with_end_position() -> None:
    assert (
        format_span(_msg(line=42, column=7, endLine=43, endColumn=2)) == "`42:7`-`43:2`"
    )


def test_message_diff_merges_location_changes() -> None:
    """All location fields collapse into a single 'Moved from' sentence."""
    old = _msg()
    new = _msg(line=2, column=1, endLine=2, endColumn=6)
    assert message_diff(ChangedMessage(old=old, new=new)) == (
        "Moved from `1:0`-`1:5` to `2:1`-`2:6`."
    )


def test_caret_hint_returns_empty_when_mostly_changed() -> None:
    """When more than 60% of the text differs, carets are noise and are skipped."""
    assert _caret_hint("hello world", "goodbye universe") == ""


@pytest.mark.parametrize(
    ("old_symbol", "new_symbol", "expected"),
    [
        ("used-before-assignment", "possibly-used-before-assignment", True),
        ("abstract-method", "no-abstract-method", True),
        ("useless-suppression", "locally-disabled", False),
        ("too-complex", "too-many-locals", False),
        # Similar-looking but unrelated symbols must stay below the threshold.
        ("unused-variable", "unused-import", False),
        ("no-member", "no-name-in-module", False),
    ],
)
def test_is_symbol_rename(old_symbol: str, new_symbol: str, expected: bool) -> None:
    old = _msg(symbol=old_symbol)
    new = _msg(symbol=new_symbol)
    assert _is_symbol_rename(old, new) is expected


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (
            ("undefined-variable", "Undefined variable 'offset'"),
            (
                "possibly-used-before-assignment",
                "Possibly using variable 'offset' before assignment",
            ),
            True,
        ),
        (
            ("undefined-variable", "Undefined variable 'offset'"),
            (
                "possibly-used-before-assignment",
                "Possibly using variable 'size' before assignment",
            ),
            False,
        ),
        (
            ("too-many-locals", "Too many local variables (20/15)"),
            ("too-many-branches", "Too many branches (20/12)"),
            False,
        ),
        # Pragma bookkeeping quotes the symbol it is about, not the code.
        (
            ("useless-suppression", "Useless suppression of 'no-member'"),
            ("suppressed-message", "Suppressed 'no-member' (from line 3)"),
            False,
        ),
    ],
)
def test_is_same_subject(
    old: tuple[str, str], new: tuple[str, str], expected: bool
) -> None:
    old_msg = _msg(symbol=old[0], message=old[1])
    new_msg = _msg(symbol=new[0], message=new[1])
    assert _is_same_subject(old_msg, new_msg) is expected


def test_message_diff_field_on_one_side_only() -> None:
    """A field present on only one side must not crash the diff rendering."""
    old = _msg()
    new = _msg(suggestion="use x instead")
    diff = message_diff(ChangedMessage(old=old, new=new))
    assert "suggestion: `None` → `use x instead`" in diff


def test_message_diff_multiline_value_diffs_line_by_line() -> None:
    """Multi-line messages (e.g. duplicate-code) diff per line, keeping context."""
    old = _msg(message="Similar lines in 2 files\n==a:[10:14]\nresult = []")
    new = _msg(message="Similar lines in 2 files\n==a:[10:15]\nresult = []")
    assert message_diff(ChangedMessage(old=old, new=new)) == (
        "```diff\n"
        "  Similar lines in 2 files\n"
        "- ==a:[10:14]\n"
        "+ ==a:[10:15]\n"
        "           ^\n"
        "  result = []\n"
        "```"
    )


def test_comparator_batched(golden_master: GoldenMaster) -> None:
    fixture = Path(__file__).parent / "batched_cases"
    comparator = Comparator.from_json(
        fixture / "main_BATCHIDX.json",
        fixture / "pr_BATCHIDX.json",
        batches=2,
    )
    golden_master.check(
        lambda: _summarize(comparator),
        fixture / "expected_comparator.json",
        serializer=json_serializer(),
        comparison=JSON_COMPARISON,
    )


_FIX = {
    "description": "Use a generator instead of a list comprehension",
    "applicability": "unsafe",
    "edits": [
        {"line": 2, "column": 7, "endLine": 2, "endColumn": 8, "newText": ""},
        {"line": 2, "column": 37, "endLine": 2, "endColumn": 38, "newText": ""},
    ],
}
_PREVIEW = (
    "-if any([apple > 2 for apple in basket]):\n"
    "+if any(apple > 2 for apple in basket):"
)


def test_message_diff_shows_a_new_fix_as_a_code_diff() -> None:
    """The raw edits of a fix are unreadable, the diff of the code is shown."""
    new = _msg(fix=_FIX, fixPreview=_PREVIEW)
    assert message_diff(ChangedMessage(old=_msg(), new=new)) == (
        "New unsafe fix: Use a generator instead of a list comprehension\n"
        f"```diff\n{_PREVIEW}\n```"
    )
    assert message_diff(ChangedMessage(old=new, new=_msg())).startswith(
        "Removed unsafe fix: Use a generator"
    )


def test_message_diff_shows_both_fixes_when_the_fix_changed() -> None:
    old = _msg(fix=_FIX, fixPreview=_PREVIEW)
    new = _msg(fix={**_FIX, "applicability": "safe"}, fixPreview=_PREVIEW)
    diff = message_diff(ChangedMessage(old=old, new=new))
    assert diff.startswith("Previous unsafe fix: Use a generator")
    assert "\n\nNew safe fix: Use a generator" in diff
    assert "edits" not in diff


def test_format_fix_without_fix() -> None:
    assert format_fix(_msg()) == ""
