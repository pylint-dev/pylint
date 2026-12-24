# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

from pathlib import Path

import pytest
from git import Actor
from git.repo import Repo

from pylint.testutils._primer.shared_clones import (
    get_main_checkout,
    use_shared_clones,
)


@pytest.fixture(name="main_checkout")
def fixture_main_checkout(tmp_path: Path) -> Path:
    path = tmp_path.resolve() / "main"
    author = Actor("Cat", "cat@example.com")
    with Repo.init(path) as repo:
        repo.index.commit("Add a cat", author=author, committer=author)
    return path


@pytest.fixture(name="worktree")
def fixture_worktree(main_checkout: Path) -> Path:
    path = main_checkout.parent / "worktree"
    with Repo(main_checkout) as repo:
        repo.git.worktree("add", "--detach", str(path))
    return path


def test_get_main_checkout(main_checkout: Path, worktree: Path) -> None:
    assert get_main_checkout(main_checkout) == main_checkout
    assert get_main_checkout(worktree) == main_checkout


def test_get_main_checkout_of_bare_repository(
    main_checkout: Path, tmp_path: Path
) -> None:
    """There is no main checkout, so the worktree keeps its own clones."""
    path = tmp_path.resolve() / "worktree_of_bare"
    with (
        Repo(main_checkout) as repo,
        repo.clone(tmp_path / "bare.git", bare=True) as bare,
    ):
        bare.git.worktree("add", "--detach", str(path))
    assert get_main_checkout(path) == path


@pytest.mark.parametrize("directory", [".", "tests"])
def test_use_shared_clones(
    directory: str,
    main_checkout: Path,
    worktree: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (worktree / directory).mkdir(exist_ok=True)
    monkeypatch.chdir(worktree / directory)
    use_shared_clones(worktree)
    assert Path.cwd() == main_checkout


def test_use_shared_clones_from_outside(
    worktree: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    use_shared_clones(worktree)
    assert Path.cwd() == tmp_path.resolve()
