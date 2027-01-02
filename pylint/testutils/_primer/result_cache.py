# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Store the result of linting a package, to reuse it while nothing changed.

The results are next to the clones, so git worktrees share them too.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
import time
from importlib.metadata import distributions
from pathlib import Path

import astroid
from git.repo import Repo

import pylint
from pylint.testutils._primer.package_to_lint import (
    PRIMER_DIRECTORY_PATH,
    PackageToLint,
)
from pylint.testutils._primer.primer_command import PackageData

RESULTS_DIRECTORY = PRIMER_DIRECTORY_PATH / ".results"
MAX_AGE_IN_SECONDS = 30 * 24 * 60 * 60


def _hash_directory(directory: Path) -> str:
    """Hash names and contents, so that uncommitted changes count too."""
    digest = hashlib.sha256()
    for path in sorted(directory.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            content = hashlib.sha256(path.read_bytes()).hexdigest()
            digest.update(f"{path.relative_to(directory)} {content}\n".encode())
    return digest.hexdigest()


def get_result_path(package: PackageToLint) -> Path:
    """Get where to store a result, from a hash of everything it depends on."""
    with Repo(package.clone_directory) as repo:
        clone_state = [repo.head.object.hexsha, repo.git.diff("HEAD")]
    # The installed packages change what astroid is able to infer. The version of
    # pylint does not matter, as its code is hashed.
    installed = {
        f"{distribution.name}=={distribution.version}"
        for distribution in distributions()
        if distribution.name != "pylint"
    }
    inputs = [
        _hash_directory(Path(pylint.__file__).parent),
        _hash_directory(Path(astroid.__file__).parent),
        sorted(installed),
        sys.version,
        sys.platform,
        repr(package),
        clone_state,
    ]
    key = hashlib.sha256(json.dumps(inputs).encode()).hexdigest()
    return RESULTS_DIRECTORY / f"{key}.json.gz"


def load_result(path: Path) -> PackageData | None:
    if not path.exists():
        return None
    # Results that are still used are not old
    path.touch()
    result: PackageData = json.loads(gzip.decompress(path.read_bytes()))
    return result


def store_result(path: Path, result: PackageData) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Another process never sees a file that is only half written
    temporary_path = path.with_suffix(".tmp")
    temporary_path.write_bytes(gzip.compress(json.dumps(result).encode()))
    temporary_path.replace(path)
    oldest = time.time() - MAX_AGE_IN_SECONDS
    for other_path in path.parent.glob("*.json.gz"):
        if other_path.stat().st_mtime < oldest:
            other_path.unlink()
