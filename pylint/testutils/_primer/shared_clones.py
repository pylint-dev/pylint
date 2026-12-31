# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Share the clones of the primer between the git worktrees of a repository."""

from __future__ import annotations

import os
from pathlib import Path

from git.repo import Repo


def get_main_checkout(checkout: Path) -> Path:
    """Get the checkout that owns the git directory ``checkout`` is using.

    This is ``checkout`` itself, unless it was created with ``git worktree add``.
    """
    with Repo(checkout) as repo:
        common_directory = Path(repo.common_dir).resolve()
    # The git directory of a bare repository or a submodule is not in a checkout
    if common_directory.name != ".git":
        return checkout
    return common_directory.parent


def use_shared_clones(checkout: Path) -> None:
    """Move to the main checkout, as clones are relative to the current directory.

    Someone launching the primer from outside of ``checkout`` chose where to put the
    clones, so do nothing in this case.
    """
    if Path.cwd().resolve().is_relative_to(checkout):
        os.chdir(get_main_checkout(checkout))
