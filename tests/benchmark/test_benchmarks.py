# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Benchmarks measured by CodSpeed, see ``.github/workflows/codspeed.yaml``.

CodSpeed measures most benchmarks in simulation mode: it counts the CPU
instructions of the test process and of the processes it starts, such as
``--jobs`` workers, instead of time. Results do not depend on the runner, and
CodSpeed records a call graph to show which function got slower.

Simulation leaves out system calls, such as reading files from disk. Only
``test_bench_cold_start`` is marked ``wall_clock`` and measured in ``walltime``
mode, to see a slower startup that comes from them. Its time depends on the
GitHub runner the job got and varies by about 30% between two runs: unless a
change touches imports or startup, a change it reports is noise.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
import tokenize
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import pytest
from astroid import MANAGER, nodes

from pylint import checkers, extensions
from pylint.checkers import BaseRawFileChecker, BaseTokenChecker
from pylint.lint import PyLinter
from pylint.testutils._primer import PackageToLint
from pylint.testutils._run import _Run as Run
from pylint.testutils.lint_module_test import PYLINTRC
from pylint.testutils.reporter_for_tests import GenericTestReporter
from pylint.utils import ASTWalker, tokenize_module
from pylint.utils.file_state import FileState

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_codspeed import BenchmarkFixture

    from pylint.checkers import BaseChecker
    from pylint.utils.ast_walker import AstCallback

ALL_CHECKS = ["--enable=all", "--enable-all-extensions"]


class NoWorkChecker(BaseRawFileChecker):
    """A checker doing nothing, to measure the cost of the framework alone."""

    name = "no-work"
    msgs = {"R9999": ("Test", "test-check", "Some helpful text.")}

    def process_module(self, node: nodes.Module) -> None:
        pass


def _framework_only_linter(jobs: int) -> PyLinter:
    linter = PyLinter(reporter=GenericTestReporter())
    linter.register_checker(NoWorkChecker(linter))
    linter.config.jobs = jobs
    return linter


def _lint(args: list[str]) -> Run:
    """Lint from a cold astroid cache, like a new pylint process would.

    CodSpeed runs a warm-up round before measuring: without clearing the cache
    the measured round would skip parsing and most of the inference.
    """
    MANAGER.clear_cache()
    return Run(args, reporter=GenericTestReporter(), exit=False)


def _lint_in_new_interpreter(path: Path) -> None:
    # pylint exits with a non-zero code when it emits a message, only the time
    # matters here.
    subprocess.run(
        [sys.executable, "-m", "pylint", str(path)], check=False, capture_output=True
    )


def test_bench_framework_only_many_files(
    benchmark: BenchmarkFixture, many_files: list[str]
) -> None:
    """Lint many small files with a checker doing nothing.

    Measures what pylint costs per file before any real checker runs.
    """
    linter = _framework_only_linter(jobs=1)
    benchmark(linter.check, many_files)
    assert linter.msg_status == 0, linter.reporter.messages
    assert len(linter.stats.by_module) == len(many_files)


def test_bench_all_checks_single_file(
    benchmark: BenchmarkFixture, minimal_file: Path
) -> None:
    """Configure every checker and extension, then lint one small file.

    Dominated by startup work: option parsing and plugin registration.
    """
    runner = benchmark(_lint, [str(minimal_file), *ALL_CHECKS])
    assert runner.linter.msg_status == 0, runner.linter.reporter.messages


def test_bench_all_checks_flask(
    benchmark: BenchmarkFixture, flask: PackageToLint
) -> None:
    """Lint flask with every checker and extension enabled."""
    runner = benchmark(_lint, [*flask.paths_to_lint, *ALL_CHECKS])
    assert runner.linter.stats.statement > 0


def test_bench_default_config_black(
    benchmark: BenchmarkFixture, black: PackageToLint
) -> None:
    """Lint black with the default configuration, like most users do."""
    runner = benchmark(_lint, black.paths_to_lint)
    assert runner.linter.stats.statement > 0


def _lint_one_check(path: Path, message: str) -> Run:
    return _lint(
        [
            f"--rcfile={PYLINTRC}",
            "--disable=all",
            f"--enable={message}",
            "--recursive=y",
            str(path),
        ]
    )


def test_bench_duplicate_code(
    benchmark: BenchmarkFixture, duplicate_code_data: Path
) -> None:
    """Find the code copied between the files of the duplicate-code test data.

    Every file is compared with the others once all were linted.
    """
    runner = benchmark(_lint_one_check, duplicate_code_data, "duplicate-code")
    symbols = [m.symbol for m in runner.linter.reporter.messages]
    assert "duplicate-code" in symbols, symbols


def test_bench_cyclic_import(
    benchmark: BenchmarkFixture, cyclic_import_package: Path
) -> None:
    """Find the import cycle in the cyclic-import test data."""
    runner = benchmark(_lint_one_check, cyclic_import_package, "cyclic-import")
    symbols = [m.symbol for m in runner.linter.reporter.messages]
    assert symbols == ["cyclic-import"], symbols


# Two checkers are left out, their code does nothing with the default
# configuration: ByIdManagedMessagesChecker reports what the linter found while
# reading the pragmas, and UnsupportedVersionChecker needs a 'py-version' older
# than the interpreter.
ONE_CHECKER_NAMES = (
    "AsyncChecker",
    "BadBuiltinChecker",
    "BadChainedComparisonChecker",
    "BasicChecker",
    "BasicErrorChecker",
    "BroadTryClauseChecker",
    "ClassChecker",
    "CodeStyleChecker",
    "CommentChecker",
    "ComparisonChecker",
    "ConfusingConsecutiveElifChecker",
    "ConsiderRefactorIntoWhileConditionChecker",
    "ConsiderTernaryExpressionChecker",
    "ConsiderUsingAnyOrAllChecker",
    "DataclassChecker",
    "DictInitMutateChecker",
    "DocStringChecker",
    "DocStringStyleChecker",
    "DocstringParameterChecker",
    "DunderCallChecker",
    "DunderChecker",
    "EllipsisChecker",
    "ElseifUsedChecker",
    "EncodingChecker",
    "EqWithoutHash",
    "ExceptionsChecker",
    "FormatChecker",
    "FunctionChecker",
    "ImplicitBooleanessChecker",
    "ImportsChecker",
    "LambdaExpressionChecker",
    "LoggingChecker",
    "MagicValueChecker",
    "MatchStatementChecker",
    "McCabeMethodChecker",
    "MethodArgsChecker",
    "MisdesignChecker",
    "MisplacedComparisonConstantChecker",
    "ModifiedIterationChecker",
    "MultipleTypesChecker",
    "NameChecker",
    "NestedMinMaxChecker",
    "NoSelfUseChecker",
    "NonAsciiNameChecker",
    "NotChecker",
    "OverlappingExceptionsChecker",
    "PassChecker",
    "PrivateImportChecker",
    "RecommendationChecker",
    "RedefinedLoopNameChecker",
    "RefactoringChecker",
    "RepeatedIteratorLoopChecker",
    "SetMembershipChecker",
    "SpecialMethodsChecker",
    "StdlibChecker",
    "StringConstantChecker",
    "StringFormatChecker",
    "ThreadingChecker",
    "TypeChecker",
    "TypingChecker",
    "UnicodeChecker",
    "VariablesChecker",
    "WhileChecker",
)

# The checkers that take less than a hundredth of the time of the slowest one.
# CodSpeed measured them in around 10 ms: at this size the result changed by 6%
# with the CPU of the runner alone, so they run several times in the measure.
LIGHT_CHECKER_NAMES = frozenset(
    {
        "AsyncChecker",
        "BadBuiltinChecker",
        "BadChainedComparisonChecker",
        "BroadTryClauseChecker",
        "ConfusingConsecutiveElifChecker",
        "ConsiderRefactorIntoWhileConditionChecker",
        "ConsiderTernaryExpressionChecker",
        "ConsiderUsingAnyOrAllChecker",
        "DataclassChecker",
        "DictInitMutateChecker",
        "DocStringStyleChecker",
        "DunderCallChecker",
        "DunderChecker",
        "EllipsisChecker",
        "EqWithoutHash",
        "LambdaExpressionChecker",
        "MagicValueChecker",
        "MatchStatementChecker",
        "MisplacedComparisonConstantChecker",
        "ModifiedIterationChecker",
        "NotChecker",
        "OverlappingExceptionsChecker",
        "PassChecker",
        "RedefinedLoopNameChecker",
        "SetMembershipChecker",
        "SpecialMethodsChecker",
        "ThreadingChecker",
        "WhileChecker",
    }
)
assert LIGHT_CHECKER_NAMES <= set(ONE_CHECKER_NAMES)
LIGHT_CHECKER_ROUNDS = 20


class ParsedFile(NamedTuple):
    """A file as the linter hands it to the checkers."""

    name: str
    path: str
    tree: nodes.Module
    tokens: list[tokenize.TokenInfo]
    # Where the pragmas of the file enable and disable messages.
    state: FileState


@pytest.fixture(scope="module", name="parsed_files")
def fixture_parsed_files(
    functional_tests: Path,
) -> Iterator[tuple[PyLinter, list[ParsedFile]]]:
    """A linter with every checker, and the functional tests parsed with it.

    Parsed once for all the benchmarks: under CodSpeed everything runs 10 to
    50 times slower, what is not measured too. The tests that the interpreter
    cannot parse are left out.
    """
    MANAGER.clear_cache()
    linter = PyLinter(reporter=GenericTestReporter())
    checkers.initialize(linter)
    linter.load_plugin_modules(
        f"pylint.extensions.{path.stem}"
        for path in Path(extensions.__file__).parent.glob("*.py")
        if not path.stem.startswith("_")
    )
    linter.load_plugin_configuration()
    linter.disable("all")
    files = []
    for source in sorted(functional_tests.rglob("*.py")):
        path = str(source)
        name = ".".join(source.relative_to(functional_tests).with_suffix("").parts)
        linter.set_current_module(name, path)
        tree = linter.get_ast(path, name)
        if tree is None:
            continue
        linter.file_state = FileState(name, linter.msgs_store, tree)
        try:
            tokens = tokenize_module(tree)
        except tokenize.TokenError:
            continue
        linter.process_tokens(tokens)
        files.append(ParsedFile(name, path, tree, tokens, linter.file_state))
    yield linter, files
    MANAGER.clear_cache()


def _walk(
    walker: ASTWalker, node: nodes.NodeNG
) -> Iterator[tuple[AstCallback, nodes.NodeNG]]:
    """The calls that ASTWalker.walk makes for a node, in the same order."""
    cid = node.__class__.__name__.lower()
    for callback in walker.visit_events[cid]:
        yield callback, node
    for child in node.get_children():
        yield from _walk(walker, child)
    for callback in walker.leave_events[cid]:
        yield callback, node


def _run_checker(
    linter: PyLinter,
    checker: BaseChecker,
    files: list[tuple[ParsedFile, list[tuple[AstCallback, nodes.NodeNG]]]],
    rounds: int,
) -> None:
    """Run the code of one checker on the files, like the linter does."""
    for _ in range(rounds):
        checker.open()
        for file, calls in files:
            linter.current_name = file.name
            linter.current_file = file.path
            linter.file_state = file.state
            if isinstance(checker, BaseRawFileChecker):
                checker.process_module(file.tree)
            if isinstance(checker, BaseTokenChecker):
                checker.process_tokens(file.tokens)
            for callback, node in calls:
                callback(node)
        checker.close()


@pytest.mark.one_checker
@pytest.mark.parametrize(
    "checker_name",
    [
        # Three parts taking about the same time, each in its own CI job.
        pytest.param(
            name,
            marks=(
                pytest.mark.one_checker_a_to_c
                if name < "D"
                else (
                    pytest.mark.one_checker_d_to_n
                    if name < "O"
                    else pytest.mark.one_checker_o_to_z
                )
            ),
        )
        for name in ONE_CHECKER_NAMES
    ],
)
def test_bench_one_checker(
    benchmark: BenchmarkFixture,
    parsed_files: tuple[PyLinter, list[ParsedFile]],
    checker_name: str,
) -> None:
    """Run only the code of one checker, on every functional test.

    Shows which checker got slower, where the other benchmarks only show that
    linting did. Parsing, reading the pragmas and walking the tree are done
    before the measure: together they take much longer than most checkers, a
    checker twice as slow would not be seen. The modules that the checker
    makes astroid import are also parsed before the measure, by the warm-up
    round.

    Every test is checked with the default configuration, not with its own.
    The light checkers check every test several times, to be measured on
    more than a few milliseconds.
    """
    linter, parsed = parsed_files
    (checker,) = (c for c in linter.get_checkers() if type(c).__name__ == checker_name)
    linter.disable("all")
    for message in checker.msgs.values():
        linter.enable(message[1])
    walker = ASTWalker(linter)
    walker.add_checker(checker)
    files = [(file, list(_walk(walker, file.tree))) for file in parsed]
    rounds = LIGHT_CHECKER_ROUNDS if checker_name in LIGHT_CHECKER_NAMES else 1

    def forget_messages(*_: object) -> None:
        linter.reporter.messages.clear()

    benchmark.pedantic(
        _run_checker,
        args=(linter, checker, files, rounds),
        setup=forget_messages,
        warmup_rounds=1,
    )
    assert linter.reporter.messages, f"{checker_name} raised nothing"


@pytest.mark.numpy_pandas
@pytest.mark.usefixtures("numpy_and_pandas")
def test_bench_default_config_pandas_script(
    benchmark: BenchmarkFixture, pandas_script: Path
) -> None:
    """Lint a short script using numpy and pandas, both installed.

    Most of the time goes to inferring calls into the source of pandas and
    numpy, like when linting a data analysis project.
    """
    runner = benchmark(_lint, [str(pandas_script)])
    assert runner.linter.stats.statement > 0
    assert "pandas.core.frame" in MANAGER.astroid_cache


@pytest.mark.numpy_pandas
@pytest.mark.usefixtures("numpy_and_pandas")
def test_bench_default_config_astropy_quantity_tests(
    benchmark: BenchmarkFixture, astropy: PackageToLint
) -> None:
    """Lint ``astropy/units/tests/test_quantity.py``.

    It tests ``Quantity``, a subclass of ``numpy.ndarray``: inference goes
    through the numpy brain on most nodes. astroid 4.3 made
    linting this file about 9 times slower, without any of the other
    benchmarks noticing.
    """
    path = astropy.clone_directory / "astropy" / "units" / "tests" / "test_quantity.py"
    runner = benchmark(_lint, [str(path)])
    assert runner.linter.stats.statement > 0


def _forget(modules: list[str]) -> None:
    for name in modules:
        sys.modules.pop(name, None)


def _lint_with_new_modules(path: Path, modules: list[str]) -> None:
    """Import pylint again, then lint one file, like a new ``pylint`` process."""
    _forget(modules)
    lint = importlib.import_module("pylint.lint")
    reporters = importlib.import_module("pylint.reporters")
    lint.Run(
        [f"--rcfile={PYLINTRC}", str(path)],
        reporter=reporters.CollectingReporter(),
        exit=False,
    )


def test_bench_cold_start_in_process(
    benchmark: BenchmarkFixture, minimal_file: Path, pylint_modules: list[str]
) -> None:
    """Like ``test_bench_cold_start``, measured in simulation mode.

    Imports pylint, its checkers, astroid and its brains again, then lints one
    small file. Catches a slower import or startup with a call graph.
    The standard library stays imported, only ``test_bench_cold_start``
    sees a slow new standard library import.
    """
    originals = {
        name: sys.modules[name] for name in pylint_modules if name in sys.modules
    }
    try:
        benchmark(_lint_with_new_modules, minimal_file, pylint_modules)
        assert sys.modules["pylint.lint"] is not originals["pylint.lint"]
    finally:
        # The rest of the test session keeps using the modules it imported.
        _forget(pylint_modules)
        sys.modules.update(originals)


@pytest.mark.wall_clock
def test_bench_cold_start(benchmark: BenchmarkFixture, minimal_file: Path) -> None:
    """Lint one small file in a new interpreter.

    Catches what in-process benchmarks cannot see: slower imports and startup.
    Measured in wall time, so it varies with the runner: unless a change
    touches imports or startup, a change it reports is noise.
    """
    benchmark(_lint_in_new_interpreter, minimal_file)


@pytest.mark.workers
@pytest.mark.needs_two_cores
@pytest.mark.usefixtures("spawned_workers")
def test_bench_framework_only_many_files_j2(
    benchmark: BenchmarkFixture, many_files: list[str]
) -> None:
    """Like ``test_bench_framework_only_many_files``, with two worker processes.

    Measures the cost of starting workers and sending them the linter.
    """
    linter = _framework_only_linter(jobs=2)
    benchmark(linter.check, many_files)
    assert linter.msg_status == 0, linter.reporter.messages
    assert len(linter.stats.by_module) == len(many_files)
