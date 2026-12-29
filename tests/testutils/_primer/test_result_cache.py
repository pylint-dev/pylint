# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import argparse
import os
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from git import Actor
from git.repo import Repo

from pylint.testutils._primer import PackageToLint, result_cache
from pylint.testutils._primer.package_to_lint import PRIMER_DIRECTORY_PATH
from pylint.testutils._primer.primer_command import PackageData
from pylint.testutils._primer.primer_run_command import RunCommand
from pylint.testutils._primer.result_cache import (
    MAX_AGE_IN_SECONDS,
    get_result_path,
    load_result,
    store_result,
)

APPLE = PackageToLint(
    url="https://github.com/fruits/apple",
    branch="main",
    directories=["apple"],
    commit="abc123",
)
RESULT = PackageData(commit="abc123", messages=[])


@pytest.fixture(name="clone")
def fixture_clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Repo]:
    """A clone of the apple package, and small directories in place of the code."""
    monkeypatch.chdir(tmp_path)
    for name in ("pylint", "astroid"):
        module = tmp_path / name / "__init__.py"
        module.parent.mkdir()
        module.write_text("COLOR = 'red'\n", encoding="utf-8")
        monkeypatch.setattr(getattr(result_cache, name), "__file__", str(module))
    with Repo.init(APPLE.clone_directory) as repo:
        (APPLE.clone_directory / "apple.py").write_text("", encoding="utf-8")
        repo.index.add(["apple.py"])
        author = Actor("Cat", "cat@example.com")
        repo.index.commit("Add an apple", author=author, committer=author)
        yield repo


@pytest.mark.usefixtures("clone")
def test_result_path_is_stable(tmp_path: Path) -> None:
    before = get_result_path(APPLE)
    cached_bytecode = tmp_path / "pylint" / "__pycache__" / "apple.pyc"
    cached_bytecode.parent.mkdir()
    cached_bytecode.write_text("", encoding="utf-8")
    assert get_result_path(APPLE) == before


@pytest.mark.usefixtures("clone")
@pytest.mark.parametrize(
    "changed_file",
    ["pylint/__init__.py", "astroid/__init__.py", APPLE.clone_directory / "apple.py"],
)
def test_result_path_changes_with_code(changed_file: str | Path) -> None:
    before = get_result_path(APPLE)
    Path(changed_file).write_text("COLOR = 'green'\n", encoding="utf-8")
    assert get_result_path(APPLE) != before


def test_result_path_changes_with_commit(clone: Repo) -> None:
    before = get_result_path(APPLE)
    author = Actor("Cat", "cat@example.com")
    clone.index.commit("Eat the apple", author=author, committer=author)
    assert get_result_path(APPLE) != before


@pytest.mark.usefixtures("clone")
def test_result_path_changes_with_installed_packages() -> None:
    before = get_result_path(APPLE)
    banana = MagicMock(version="1.0")
    banana.name = "banana"
    with patch.object(result_cache, "distributions", return_value=[banana]):
        assert get_result_path(APPLE) != before


def test_store_and_load(tmp_path: Path) -> None:
    path = tmp_path / "results" / "apple.json.gz"
    assert load_result(path) is None
    store_result(path, RESULT)
    assert load_result(path) == RESULT
    assert list(path.parent.iterdir()) == [path]


def test_store_removes_unused_results(tmp_path: Path) -> None:
    unused, used, new = (tmp_path / f"{name}.json.gz" for name in ("a", "b", "c"))
    for path in (unused, used):
        store_result(path, RESULT)
        old = path.stat().st_mtime - MAX_AGE_IN_SECONDS - 60
        os.utime(path, (old, old))
    load_result(used)
    store_result(new, RESULT)
    assert sorted(tmp_path.iterdir()) == [used, new]


def _run(tmp_path: Path, lint_package: MagicMock) -> None:
    config = argparse.Namespace(type="main", batches=None, batchIdx=None, cache=True)
    with patch.object(RunCommand, "_lint_package", lint_package):
        RunCommand(tmp_path, {"apple": APPLE}, config).run()


@pytest.mark.usefixtures("clone")
def test_run_reuses_result(tmp_path: Path) -> None:
    lint_package = MagicMock(return_value=([], []))
    _run(tmp_path, lint_package)
    (output,) = PRIMER_DIRECTORY_PATH.glob("output_*")
    first_output = output.read_text(encoding="utf-8")
    _run(tmp_path, lint_package)
    lint_package.assert_called_once()
    assert output.read_text(encoding="utf-8") == first_output


@pytest.mark.usefixtures("clone")
def test_run_does_not_store_fatal_errors(tmp_path: Path) -> None:
    lint_package = MagicMock(return_value=([], ["A fatal error"]))
    _run(tmp_path, lint_package)
    _run(tmp_path, lint_package)
    assert lint_package.call_count == 2


@pytest.mark.usefixtures("clone")
def test_run_does_not_store_if_code_changed_meanwhile(tmp_path: Path) -> None:
    def _change_code(*_: object) -> tuple[list[object], list[object]]:
        (tmp_path / "pylint" / "cat.py").write_text("", encoding="utf-8")
        return [], []

    _run(tmp_path, MagicMock(side_effect=_change_code))
    assert not result_cache.RESULTS_DIRECTORY.exists()
