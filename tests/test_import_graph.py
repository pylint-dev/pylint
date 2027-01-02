# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# pylint: disable=redefined-outer-name

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from os.path import exists
from pathlib import Path

import pytest
from _pytest.fixtures import SubRequest

from pylint import testutils
from pylint.checkers import imports, initialize
from pylint.lint import PyLinter, Run

INPUT_DIR = Path(__file__).parent / "input"


@pytest.fixture
def dest(request: SubRequest) -> Iterator[str]:
    dest = request.param
    yield dest
    try:
        os.remove(dest)
    except FileNotFoundError:
        # file may not have been created if tests inside fixture skipped
        pass


POSSIBLE_DOT_FILENAMES = ["foo.dot", "foo.gv", "tests/regrtest_data/foo.dot"]


@pytest.mark.parametrize("dest", POSSIBLE_DOT_FILENAMES, indirect=True)
def test_dependencies_graph(dest: str) -> None:
    """DOC files are correctly generated, and the graphname is the basename."""
    imports._dependencies_graph(dest, {"labas": {"hoho", "yep"}, "hoho": {"yep"}})
    with open(dest, encoding="utf-8") as stream:
        assert stream.read().strip() == """
digraph "foo" {
rankdir=LR
charset="utf-8"
URL="." node[shape="box"]
"hoho" [];
"yep" [];
"labas" [];
"yep" -> "hoho" [];
"hoho" -> "labas" [];
"yep" -> "labas" [];
}
""".strip()


@pytest.mark.parametrize("filename", ["graph.png", "graph"])
@pytest.mark.skipif(
    any(shutil.which(x) for x in ("dot", "gv")), reason="dot or gv is installed"
)
def test_missing_graphviz(filename: str) -> None:
    """Raises if graphviz is not installed, and defaults to png if no extension given."""
    with pytest.raises(RuntimeError, match=r"Cannot generate `graph\.png`.*"):
        imports._dependencies_graph(filename, {"a": {"b", "c"}, "b": {"c"}})


@pytest.fixture
def linter() -> PyLinter:
    pylinter = PyLinter(reporter=testutils.GenericTestReporter())
    initialize(pylinter)
    return pylinter


@pytest.fixture
def remove_files() -> Iterator[None]:
    yield
    for fname in ("import.dot", "ext_import.dot", "int_import.dot"):
        try:
            os.remove(fname)
        except FileNotFoundError:
            pass


@pytest.mark.usefixtures("remove_files")
def test_checker_dep_graphs(linter: PyLinter) -> None:
    linter.set_option("persistent", False)
    linter.set_option("reports", True)
    linter.set_option("enable", "imports")
    linter.set_option("import_graph", "import.dot")
    linter.set_option("ext_import_graph", "ext_import.dot")
    linter.set_option("int_import_graph", "int_import.dot")
    linter.check([str(INPUT_DIR)])
    linter.generate_reports()
    assert exists("import.dot")
    assert exists("ext_import.dot")
    assert exists("int_import.dot")


@pytest.mark.needs_two_cores
@pytest.mark.parametrize("disabled", ["all", "cyclic-import"])
@pytest.mark.parametrize("jobs", [1, 2])
def test_internal_and_external_graphs_with_jobs(
    tmp_path: Path, jobs: int, disabled: str
) -> None:
    """Modules of the linted package are internal, whatever the number of jobs."""
    # astroid caches modules by name: "package" would replace the one of test_regr.py
    package = tmp_path / "graph_package"
    package.mkdir()
    (package / "__init__.py").touch()
    (package / "helper.py").write_text("import astroid\n", encoding="utf-8")
    (package / "main.py").write_text(
        "from graph_package import helper\n", encoding="utf-8"
    )
    internal, external = tmp_path / "internal.dot", tmp_path / "external.dot"
    Run(
        [
            "--reports=y",
            "--persistent=n",
            f"--disable={disabled}",
            "--enable=wildcard-import,RP0402",
            f"--jobs={jobs}",
            f"--int-import-graph={internal}",
            f"--ext-import-graph={external}",
            str(package),
        ],
        reporter=testutils.GenericTestReporter(),
        exit=False,
    )
    edges = {
        graph.stem: [
            line
            for line in graph.read_text(encoding="utf-8").splitlines()
            if "->" in line
        ]
        for graph in (internal, external)
    }
    assert edges == {
        "internal": ['"graph_package.main" -> "graph_package.helper" [];'],
        "external": ['"graph_package.helper" -> "astroid" [];'],
    }


@pytest.mark.parametrize("action", ["enable", "disable"])
def test_map_data_includes_packages(linter: PyLinter, action: str) -> None:
    """The main process needs the packages, even without ``cyclic-import``."""
    getattr(linter, action)("cyclic-import")
    linter.check([os.path.join(os.path.dirname(__file__), "input/func_w0401_package")])
    checker = next(c for c in linter.get_checkers() if c.name == "imports")
    *_, module_pkg = checker.get_map_data()
    assert set(module_pkg.values()) == {"input.func_w0401_package"}


_PRINT_CYCLES = """
from pylint.graph import get_cycles

# Each module imports the next one and the third one after it.
graph = {
    f"module_{i}": {f"module_{(i + 1) % 12}", f"module_{(i + 3) % 12}"}
    for i in range(12)
}
print(get_cycles(graph))
"""


def test_get_cycles_does_not_depend_on_the_hash_seed() -> None:
    """The same import graph gives the same cycles, whatever the hash seed."""
    outputs = {
        subprocess.run(
            [sys.executable, "-c", _PRINT_CYCLES],
            env={**os.environ, "PYTHONHASHSEED": seed},
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        for seed in ("0", "1", "2", "3")
    }
    assert len(outputs) == 1, outputs
