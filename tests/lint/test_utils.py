# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

import sys
import unittest.mock
from pathlib import Path, PosixPath

import pytest

from pylint.constants import full_version
from pylint.lint.utils import (
    _is_env_set_and_non_empty,
    get_fatal_error_message,
    prepare_crash_report,
)
from pylint.testutils._run import _Run as Run


def test_prepare_crash_report(tmp_path: PosixPath) -> None:
    exception_content = "Exmessage"
    python_file = tmp_path / "myfile.py"
    python_content = "from shadok import MagicFaucet"
    with open(python_file, "w", encoding="utf8") as f:
        f.write(python_content)
    template_path = None
    try:
        raise ValueError(exception_content)
    except ValueError as ex:
        template_path = prepare_crash_report(
            ex, str(python_file), str(tmp_path / "pylint-crash-%Y.txt")
        )
    assert str(tmp_path) in str(template_path)
    with open(template_path, encoding="utf8") as f:
        template_content = f.read()
    assert python_content in template_content
    assert exception_content in template_content
    assert "in test_prepare_crash_report" in template_content
    assert "raise ValueError(exception_content)" in template_content
    assert "<details open>" in template_content
    assert full_version in template_content


def test_prepare_crash_report_in_cache_dir(tmp_path: Path) -> None:
    """The crash report template is written to the given cache directory."""
    python_file = tmp_path / "myfile.py"
    python_file.write_text("x = 1\n", encoding="utf8")
    cache_dir = tmp_path / "cache"
    template_path = None
    try:
        raise ValueError("Exmessage")
    except ValueError as ex:
        template_path = prepare_crash_report(
            ex, str(python_file), "pylint-crash-%Y.txt", cache_dir
        )
    assert template_path is not None
    assert template_path.parent == cache_dir
    assert template_path.exists()
    assert "Exmessage" in template_path.read_text(encoding="utf8")


@pytest.mark.skipif(sys.platform == "win32", reason="Symlinks need extra rights")
def test_prepare_crash_report_does_not_follow_a_planted_symlink(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Another user sharing PYLINT_HOME must not make us write into our own files."""
    python_file = tmp_path / "apple.py"
    python_file.write_text("print('apple')", encoding="utf8")
    target = tmp_path / "banana.txt"
    target.write_text("banana", encoding="utf8")
    (tmp_path / "pylint-crash.txt").symlink_to(target)
    template_path = prepare_crash_report(
        ValueError("cherry"), str(python_file), str(tmp_path / "pylint-crash.txt")
    )
    assert target.read_text(encoding="utf8") == "banana"
    assert template_path == tmp_path / "pylint-crash.txt"
    assert not capsys.readouterr().err


@pytest.mark.skipif(sys.platform == "win32", reason="No POSIX permissions")
def test_prepare_crash_report_creates_a_private_cache_dir(tmp_path: Path) -> None:
    """A cache directory created for the crash report is private to the user."""
    python_file = tmp_path / "myfile.py"
    python_file.write_text("x = 1\n", encoding="utf8")
    cache_dir = tmp_path / "cache"
    prepare_crash_report(
        ValueError("Exmessage"), str(python_file), "pylint-crash-%Y.txt", cache_dir
    )
    assert cache_dir.stat().st_mode & 0o777 == 0o700


def test_get_fatal_error_message() -> None:
    python_path = "mypath.py"
    crash_path = "crash.txt"
    msg = get_fatal_error_message(python_path, Path(crash_path))
    assert python_path in msg
    assert crash_path in msg
    assert "open an issue" in msg


def test_issue_template_on_fatal_errors(capsys: pytest.CaptureFixture) -> None:
    """Test that we also create an issue template if the offending exception isn't from astroid."""
    with pytest.raises(SystemExit):
        with unittest.mock.patch(
            "astroid.MANAGER.ast_from_file", side_effect=RecursionError()
        ):
            Run([__file__])
    captured = capsys.readouterr()
    assert "Fatal error while checking" in captured.out
    assert "Please open an issue" in captured.out
    assert "Traceback" in captured.err


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, False),
        ("", False),
        (0, True),
        (1, True),
        (False, True),
        ("on", True),
    ],
    ids=repr,
)
def test_is_env_set_and_non_empty(
    monkeypatch: pytest.MonkeyPatch, value: object, expected: bool
) -> None:
    """Test the function returns True if the environment variable is set and non-empty."""
    env_var = "TEST_VAR"
    if value is not None:
        monkeypatch.setenv(env_var, str(value))

    assert _is_env_set_and_non_empty(env_var) is expected
