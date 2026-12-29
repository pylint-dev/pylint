# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Shared fixtures for the CodSpeed benchmarks.

Without ``--codspeed`` the ``benchmark`` fixture from ``pytest-codspeed`` calls
the measured function once, so every benchmark also runs as a plain test in
the normal test suite. Benchmarks over a primer project need to clone it, so
they only run when CodSpeed is measuring.
"""

from __future__ import annotations

import importlib.util
import json
import multiprocessing
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from pylint.testutils._primer import PackageToLint
from pylint.testutils.lint_module_test import PYLINTRC

HERE = Path(__file__).parent
PRIMER_PACKAGES = HERE.parent / "primer" / "packages_to_prime.json"
MINIMAL_FILE = HERE.parent / "input" / "benchmark_minimal_file.py"
PANDAS_SCRIPT = HERE.parent / "input" / "benchmark_pandas_script.py"
DUPLICATE_CODE_DATA = HERE.parent / "regrtest_data" / "duplicate_code"
CYCLIC_IMPORT_PACKAGE = HERE.parent / "input" / "func_w0401_package"
FUNCTIONAL_DIR = HERE.parent / "functional"
# The functional tests of the last minor release, see 'functional_tests' below.
FROZEN_FUNCTIONAL_TESTS = HERE / "frozen_functional_tests.json"


def _codspeed_enabled(config: pytest.Config) -> bool:
    return bool(
        config.getoption("--codspeed") or os.environ.get("CODSPEED_ENV") is not None
    )


def _primer_package(name: str, config: pytest.Config) -> PackageToLint:
    """Clone a package from the primer at its pinned commit.

    Benchmarks reuse the primer pins, so a primer bump also moves the
    benchmark baseline: CodSpeed shows that as a change on the bump's PR.
    """
    if not _codspeed_enabled(config):
        pytest.skip("Clones a primer project, only run with --codspeed")
    packages = json.loads(PRIMER_PACKAGES.read_text(encoding="utf8"))
    package = PackageToLint(**packages[name])
    package.lazy_clone()
    return package


@pytest.fixture(scope="session")
def flask(request: pytest.FixtureRequest) -> PackageToLint:
    return _primer_package("flask", request.config)


@pytest.fixture(scope="session")
def black(request: pytest.FixtureRequest) -> PackageToLint:
    return _primer_package("black", request.config)


@pytest.fixture(scope="session")
def astropy(request: pytest.FixtureRequest) -> PackageToLint:
    return _primer_package("astropy", request.config)


@pytest.fixture(scope="session")
def functional_tests(request: pytest.FixtureRequest) -> Path:
    """The directory of functional tests that the 'one checker' benchmarks check.

    With CodSpeed, the tests of the last minor release, cloned at a pinned
    commit: a pull request that adds a functional test would otherwise make
    the checkers it exercises look slower. The release of a minor version
    moves the pin along with the primer ones, see 'update_primer_commits.py':
    CodSpeed shows the new baseline on the release's pull request.
    Without CodSpeed, the tests of this checkout, to run offline.
    """
    if not _codspeed_enabled(request.config):
        return FUNCTIONAL_DIR
    packages = json.loads(FROZEN_FUNCTIONAL_TESTS.read_text(encoding="utf8"))
    pylint = PackageToLint(**packages["pylint"])
    pylint.lazy_clone()
    return Path(pylint.paths_to_lint[0])


@pytest.fixture(scope="session")
def numpy_and_pandas(request: pytest.FixtureRequest) -> None:
    """Make sure numpy and pandas are installed, for pylint to infer into them.

    Without them pylint gives up on every call into numpy or pandas and the
    benchmark measures almost nothing: fail instead when CodSpeed measures.
    """
    for name in ("numpy", "pandas"):
        if importlib.util.find_spec(name) is None:
            message = f"{name} is not installed, see the 'benchmark' dependency group"
            if _codspeed_enabled(request.config):
                pytest.fail(message)
            pytest.skip(message)


@pytest.fixture
def spawned_workers() -> Iterator[None]:
    """Start the ``--jobs`` workers with ``spawn``, inside the measured call.

    Since Python 3.14 workers are forked from a server process that starts the
    first time a pool needs it. ``pytest-codspeed`` calls the benchmark once
    before measuring: the server would start then, unmeasured, and so would
    every worker forked from it. ``spawn`` starts each worker from the
    measured call, and costs about what a ``pylint --jobs`` command pays to
    start its server and workers.
    """
    previous = multiprocessing.get_start_method(allow_none=True)
    multiprocessing.set_start_method("spawn", force=True)
    yield
    multiprocessing.set_start_method(previous, force=True)


@pytest.fixture(scope="session")
def minimal_file() -> Path:
    return MINIMAL_FILE


@pytest.fixture(scope="session")
def pandas_script() -> Path:
    return PANDAS_SCRIPT


@pytest.fixture(scope="session")
def duplicate_code_data() -> Path:
    """The test data of the duplicate-code check: many small copied files."""
    return DUPLICATE_CODE_DATA


@pytest.fixture(scope="session")
def cyclic_import_package() -> Path:
    """The test data of the cyclic-import check: a package with an import cycle."""
    return CYCLIC_IMPORT_PACKAGE


@pytest.fixture(scope="session")
def many_files(tmp_path_factory: pytest.TempPathFactory) -> list[str]:
    """Distinct copies of the minimal file: pylint skips a path given twice."""
    directory = tmp_path_factory.mktemp("many_files")
    paths = []
    for i in range(100):
        path = directory / f"module_{i}.py"
        path.write_text(MINIMAL_FILE.read_text(encoding="utf8"), encoding="utf8")
        paths.append(str(path))
    return paths


_LIST_PYLINT_MODULES = """
import sys
before = set(sys.modules)
from pylint.lint import Run
from pylint.reporters import CollectingReporter
Run(sys.argv[1:], reporter=CollectingReporter(), exit=False)
for name in sorted(set(sys.modules) - before):
    top = name.partition(".")[0]
    if top not in sys.stdlib_module_names and not top.startswith("_"):
        print(name)
"""


@pytest.fixture(scope="session")
def pylint_modules() -> list[str]:
    """The modules outside the standard library loaded to lint a small file.

    Listed in a new interpreter, as this test session already imported them.
    """
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            _LIST_PYLINT_MODULES,
            f"--rcfile={PYLINTRC}",
            str(MINIMAL_FILE),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.split()
