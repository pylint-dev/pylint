# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests for the 'per-file-ignores' option.

The expected matches were checked against ruff 0.16's ``lint.per-file-ignores``.
"""

from __future__ import annotations

import argparse
import sys
from io import StringIO
from pathlib import Path

import pytest
from pytest import CaptureFixture, MonkeyPatch

from pylint import checkers
from pylint.config.config_initialization import _config_initialization
from pylint.config.per_file_ignores import (
    PerFileIgnore,
    _compile,
    _glob_to_regex,
    _GlobError,
    _per_file_ignores_transformer,
)
from pylint.lint import PyLinter
from pylint.reporters.text import TextReporter
from pylint.testutils import create_files
from pylint.testutils._run import _Run as Run
from pylint.typing import FileItem

IS_WINDOWS = sys.platform == "win32"

FILES = ["a.py", "tests/t.py", "tests/sub/u.py", "pkg/__init__.py", "pkg/m.py"]
"""The files of the project in every test, relative to its root."""


@pytest.mark.parametrize(
    "pattern,expected",
    [
        # '*' and '?' also match '/', so 'tests/*' reaches nested directories
        ("tests/*", {"tests/t.py", "tests/sub/u.py"}),
        ("tests/*.py", {"tests/t.py", "tests/sub/u.py"}),
        ("tests?t.py", {"tests/t.py"}),
        ("tests/s?b/*", {"tests/sub/u.py"}),
        ("*/m.py", {"pkg/m.py"}),
        ("*.py", set(FILES)),
        # A pattern without '/' also matches the base name, in any directory
        ("__init__.py", {"pkg/__init__.py"}),
        ("u.py", {"tests/sub/u.py"}),
        # A directory does not match the files inside it
        ("tests", set()),
        ("tests/", set()),
        # The pattern is normalized after being joined to its root
        ("./tests/*", {"tests/t.py", "tests/sub/u.py"}),
        ("../proj/pkg/*", {"pkg/__init__.py", "pkg/m.py"}),
        # '**' matches zero or more directories
        ("**/u.py", {"tests/sub/u.py"}),
        ("**", set(FILES)),
        ("tests/**", {"tests/t.py", "tests/sub/u.py"}),
        ("tests/**/u.py", {"tests/sub/u.py"}),
        ("tests/**/t.py", {"tests/t.py"}),
        ("pkg/***", {"pkg/__init__.py", "pkg/m.py"}),
        ("pkg**", {"pkg/__init__.py", "pkg/m.py"}),
        # Character classes and alternatives
        ("[pt]*/m.py", {"pkg/m.py"}),
        ("pkg/[!_]*", {"pkg/m.py"}),
        ("pkg/[^_]*", {"pkg/m.py"}),
        ("[a-b].py", {"a.py"}),
        ("[-a].py", {"a.py"}),
        ("[]a].py", {"a.py"}),
        (
            "{pkg,tests}/*",
            {"pkg/__init__.py", "pkg/m.py", "tests/t.py", "tests/sub/u.py"},
        ),
        ("{a,{m,t}}.py", {"a.py", "pkg/m.py", "tests/t.py"}),
        # Matching is case-sensitive
        ("TESTS/*", set()),
        # '!' negates the pattern
        ("!tests/*", {"a.py", "pkg/__init__.py", "pkg/m.py"}),
        ("!__init__.py", set(FILES) - {"pkg/__init__.py"}),
    ],
)
def test_pattern_matching(pattern: str, expected: set[str]) -> None:
    root = Path("/proj").absolute()
    compiled = _compile(pattern, str(root), frozenset())
    matched = {
        file
        for file in FILES
        if compiled.applies_to(Path(file).name, f"{root.as_posix()}/{file}")
    }
    assert matched == expected


def test_absolute_pattern(tmp_path: Path) -> None:
    compiled = _compile(f"{tmp_path}/pkg/*", "/elsewhere", frozenset())
    assert compiled.applies_to("m.py", f"{tmp_path.as_posix()}/pkg/m.py")
    assert not compiled.applies_to("m.py", "/elsewhere/pkg/m.py")


def test_command_line_patterns_are_not_anchored() -> None:
    linter = PyLinter()
    checkers.initialize(linter)
    _config_initialization(linter, ["--per-file-ignores=a.py:W0611"])
    assert linter.config.per_file_ignores == (PerFileIgnore("a.py", "W0611"),)


@pytest.mark.skipif(IS_WINDOWS, reason="'\\' is a path separator on Windows")
def test_escape() -> None:
    assert _glob_to_regex(r"a\*.py").match("a*.py")
    assert not _glob_to_regex(r"a\*.py").match("ab.py")


@pytest.mark.parametrize(
    "glob,error",
    [
        ("pkg/[", "unclosed character class"),
        ("[!]", "unclosed character class"),
        ("{a,b", "unclosed alternate group"),
        ("a}", "unopened alternate group"),
        ("[z-a]", "bad character range"),
        pytest.param(
            "a\\",
            "dangling",
            marks=pytest.mark.skipif(IS_WINDOWS, reason="no escape on Windows"),
        ),
    ],
)
def test_invalid_glob(glob: str, error: str) -> None:
    with pytest.raises(_GlobError, match=error):
        _glob_to_regex(glob)


def test_transformer() -> None:
    assert not _per_file_ignores_transformer("")
    assert _per_file_ignores_transformer(
        " {pkg,tests}/*:W0611 ,\n !a.py : unused-import,C:\\x\\*.py:W"
    ) == (
        PerFileIgnore("{pkg,tests}/*", "W0611"),
        PerFileIgnore("!a.py", "unused-import"),
        PerFileIgnore("C:\\x\\*.py", "W"),
    )
    assert str(PerFileIgnore("tests/*", "W0611", "/proj")) == "tests/*:W0611"


@pytest.mark.parametrize(
    "value,error",
    [
        ("tests/*", "expected <pattern>:<message>"),
        (":W0611", "expected <pattern>:<message>"),
        ("tests/*:", "expected <pattern>:<message>"),
        ("tests/[:W0611", "Invalid glob 'tests/\\[' in 'tests/\\[:W0611'"),
        ("!{a:W0611", "Invalid glob '!{a'"),
    ],
)
def test_transformer_invalid(value: str, error: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError, match=error):
        _per_file_ignores_transformer(value)


def _lint(
    *args: str,
    files: tuple[str, ...] = ("a.py", "tests", "pkg"),
    enable: str = "unused-import,useless-suppression,unknown-option-value",
) -> set[str]:
    """Lint the project in the current directory and return '<path>:<symbol>' lines."""
    out = StringIO()
    Run(
        [
            "--score=n",
            "--msg-template={path}:{symbol}",
            "--disable=all",
            f"--enable={enable}",
            *args,
            *files,
        ],
        reporter=TextReporter(out),
        exit=False,
    )
    return {
        line.replace("\\", "/")
        for line in out.getvalue().splitlines()
        if line and not line.startswith("*")
    }


@pytest.fixture(name="project")
def project_fixture(tmp_path: Path, monkeypatch: MonkeyPatch) -> Path:
    """A project where every module has an unused import."""
    create_files([str(tmp_path / file) for file in FILES])
    for file in FILES:
        (tmp_path / file).write_text('"""Docstring."""\nimport os\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_toml(project: Path) -> None:
    (project / "pyproject.toml").write_text(
        """
[tool.pylint."messages control".per-file-ignores]
"tests/*" = ["unused-import"]
"m.py" = ["W0611", "missing-module-docstring"]
""",
        encoding="utf-8",
    )
    assert _lint("--rcfile=pyproject.toml") == {"a.py:unused-import"}


def test_patterns_are_relative_to_configuration_file(
    project: Path, monkeypatch: MonkeyPatch
) -> None:
    (project / "pylintrc").write_text(
        "[MESSAGES CONTROL]\nper-file-ignores=\n  tests/sub/*:unused-import,\n"
        "  {pkg,a}*:unused-import\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(project / "tests")
    assert _lint("--rcfile=../pylintrc", files=(".",)) == {"t.py:unused-import"}
    # On the command line, patterns are relative to the current directory
    assert _lint(
        "--rcfile=../pylintrc",
        "--per-file-ignores=t.py:unused-import",
        files=(".",),
    ) == {"sub/u.py:unused-import"}


def test_command_line_replaces_and_extends(project: Path) -> None:
    (project / "pylintrc").write_text(
        "[MESSAGES CONTROL]\nper-file-ignores=tests/*:unused-import\n",
        encoding="utf-8",
    )
    assert _lint("--rcfile=pylintrc", "--per-file-ignores=pkg/*:unused-import") == {
        "a.py:unused-import",
        "tests/t.py:unused-import",
        "tests/sub/u.py:unused-import",
    }
    assert _lint(
        "--rcfile=pylintrc", "--extend-per-file-ignores=pkg/*:unused-import"
    ) == {"a.py:unused-import"}


@pytest.mark.parametrize("message", ["W0611", "unused-import", "variables", "W", "all"])
@pytest.mark.usefixtures("project")
def test_message_selectors(message: str) -> None:
    assert _lint(f"--per-file-ignores=!a.py:{message}") == {"a.py:unused-import"}


@pytest.mark.usefixtures("project")
def test_negated_patterns_apply_independently() -> None:
    assert _lint("--per-file-ignores=!tests/*:W0611,!pkg/*:W0611") == set()


@pytest.mark.needs_two_cores
@pytest.mark.usefixtures("project")
def test_parallel() -> None:
    assert _lint("-j2", "--per-file-ignores=!pkg/*:W0611") == {"pkg/m.py:unused-import"}


def test_checkers_do_not_depend_on_the_previous_file(project: Path) -> None:
    """A worker of a parallel run prepares its checkers again for each file."""
    out = StringIO()
    linter = Run(
        [
            "--disable=all",
            "--enable=unused-import",
            "--per-file-ignores=t.py:unused-import",
            "--msg-template={path}:{symbol}",
            "a.py",
        ],
        reporter=TextReporter(out),
        exit=False,
    ).linter
    for name in ("t", "a"):
        path = str(project / "tests" / "t.py") if name == "t" else str(project / "a.py")
        linter.check_single_file_item(FileItem(name, path, name))
    # Once from Run, once from the loop
    assert out.getvalue().count("a.py:unused-import") == 2


def test_pragma_for_an_ignored_message_is_useless(project: Path) -> None:
    (project / "a.py").write_text(
        '"""Docstring."""\nimport os  # pylint: disable=unused-import\n',
        encoding="utf-8",
    )
    assert _lint("--per-file-ignores=a.py:unused-import", files=("a.py",)) == {
        "a.py:useless-suppression"
    }


@pytest.mark.usefixtures("project")
def test_invalid_messages() -> None:
    result = _lint(
        "--enable=useless-option-value",
        "--per-file-ignores=a.py:not-a-message,a.py:RP0401,a.py:W0332",
        files=("a.py",),
    )
    assert result == {
        "Command line or configuration file:unknown-option-value",
        "Command line or configuration file:useless-option-value",
        "a.py:unused-import",
    }


@pytest.mark.parametrize(
    "jobs", [1, pytest.param(2, marks=pytest.mark.needs_two_cores)]
)
def test_duplicate_code(tmp_path: Path, monkeypatch: MonkeyPatch, jobs: int) -> None:
    """The lines of an ignored file are left out of duplicate-code."""
    code = "\n".join(f"apple_{i} = {i}" for i in range(10)) + "\n"
    for name in ("first.py", "second.py", "third.py"):
        (tmp_path / name).write_text(code, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    result = _lint(
        f"--jobs={jobs}",
        "--msg-template={symbol}:{msg}",
        "--per-file-ignores=first.py:duplicate-code",
        files=("first.py", "second.py", "third.py"),
        enable="duplicate-code",
    )
    assert {"==second:[0:10]", "==third:[0:10]"} <= result
    assert "==first:[0:10]" not in result


def test_generated_configuration_round_trips(
    project: Path, capsys: CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        Run(
            [
                "--per-file-ignores={pkg,tests}/*:W0611,{pkg,tests}/*:C0114,!a.py:W",
                "--generate-toml-config",
            ],
            exit=False,
        )
    toml = capsys.readouterr().out
    assert (
        '[tool.pylint."messages control".per-file-ignores]\n'
        '"{pkg,tests}/*" = ["W0611", "C0114"]\n'
        '"!a.py" = ["W"]\n'
    ) in toml
    (project / "pyproject.toml").write_text(toml, encoding="utf-8")
    assert _lint("--rcfile=pyproject.toml") == {"a.py:unused-import"}

    with pytest.raises(SystemExit):
        Run(["--per-file-ignores=!a.py:W", "--generate-rcfile"], exit=False)
    assert "per-file-ignores=!a.py:W\n" in capsys.readouterr().out
