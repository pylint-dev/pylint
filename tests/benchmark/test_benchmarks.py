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

import functools
import importlib
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from astroid import MANAGER, nodes

from pylint import checkers, extensions
from pylint.checkers import BaseRawFileChecker
from pylint.lint import PyLinter
from pylint.testutils._primer import PackageToLint
from pylint.testutils._run import _Run as Run
from pylint.testutils.functional import FunctionalTestFile
from pylint.testutils.lint_module_test import PYLINTRC, LintModuleTest
from pylint.testutils.reporter_for_tests import GenericTestReporter

if TYPE_CHECKING:
    from pytest_codspeed import BenchmarkFixture

ALL_CHECKS = ["--enable=all", "--enable-all-extensions"]
FUNCTIONAL_DIR = Path(__file__).parent.parent / "functional"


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


@functools.cache
def _checker_messages() -> dict[str, frozenset[str]]:
    """The messages of each checker class, extensions included."""
    linter = PyLinter()
    checkers.initialize(linter)
    linter.load_plugin_modules(
        f"pylint.extensions.{path.stem}"
        for path in Path(extensions.__file__).parent.glob("*.py")
        if not path.stem.startswith("_")
    )
    return {
        type(checker).__name__: frozenset(msg[1] for msg in checker.msgs.values())
        for checker in linter.get_checkers()
    }


class OneCheckerTest(LintModuleTest):
    """A functional test where only the messages of one checker are enabled."""

    def __init__(self, test_file: FunctionalTestFile, messages: frozenset[str]):
        super().__init__(test_file)
        # The messages the test's configuration disabled stay disabled.
        self.messages = {m for m in messages if self._linter.is_message_enabled(m)}
        self._linter.disable("all")
        for message in self.messages:
            self._linter.enable(message)

    def lint(self) -> None:
        """Lint from a cold cache, keeping only the messages of the last round."""
        MANAGER.clear_cache()
        self._linter.reporter.messages.clear()
        self._linter.check([self._test_file.source])


@pytest.mark.one_checker
@pytest.mark.parametrize(
    ("checker", "path"),
    [
        ("AsyncChecker", "n/not_async_context_manager.py"),
        ("BadBuiltinChecker", "ext/bad_builtin/bad_builtin_extension.py"),
        ("BadChainedComparisonChecker", "b/bad_chained_comparison.py"),
        ("BasicChecker", "u/unreachable.py"),
        ("BasicErrorChecker", "a/abstract/abstract_class_instantiated.py"),
        ("BroadTryClauseChecker", "ext/broad_try_clause/broad_try_clause_extension.py"),
        ("ByIdManagedMessagesChecker", "u/use/use_symbolic_message_instead.py"),
        ("ClassChecker", "u/useless/useless_parent_delegation.py"),
        ("CodeStyleChecker", "ext/code_style/cs_consider_using_assignment_expr.py"),
        ("CommentChecker", "ext/empty_comment/empty_comment.py"),
        ("ComparisonChecker", "c/comparison_with_callable.py"),
        ("ConfusingConsecutiveElifChecker", "ext/confusing_elif/confusing_elif.py"),
        (
            "ConsiderRefactorIntoWhileConditionChecker",
            "ext/consider_refactoring_into_while_condition/consider_refactoring_into_while_condition.py",
        ),
        (
            "ConsiderTernaryExpressionChecker",
            "ext/consider_ternary_expression/consider_ternary_expression.py",
        ),
        ("ConsiderUsingAnyOrAllChecker", "ext/for_any_all/for_any_all.py"),
        ("DataclassChecker", "i/invalid/invalid_field_call.py"),
        ("DictInitMutateChecker", "ext/dict_init_mutate.py"),
        ("DocStringChecker", "m/missing/missing_function_docstring_min_length.py"),
        ("DocStringStyleChecker", "ext/docstyle/docstyle_quotes.py"),
        (
            "DocstringParameterChecker",
            "ext/docparams/parameter/missing_param_doc_required_Sphinx.py",
        ),
        ("DunderCallChecker", "u/unnecessary/unnecessary_dunder_call.py"),
        ("DunderChecker", "ext/bad_dunder/bad_dunder_name.py"),
        ("EllipsisChecker", "u/unnecessary/unnecessary_ellipsis.py"),
        ("ElseifUsedChecker", "ext/check_elif/check_elif.py"),
        ("EncodingChecker", "f/fixme_docstring.py"),
        ("EqWithoutHash", "ext/eq_without_hash/eq_without_hash.py"),
        ("ExceptionsChecker", "r/raise_missing_from.py"),
        ("FormatChecker", "t/too/too_many_lines_disabled.py"),
        ("FunctionChecker", "c/contextmanager_generator_missing_cleanup.py"),
        (
            "ImplicitBooleanessChecker",
            "u/use/use_implicit_booleaness_not_comparison.py",
        ),
        ("ImportsChecker", "i/import_error.py"),
        ("LambdaExpressionChecker", "u/unnecessary/unnecessary_lambda_assignment.py"),
        ("LoggingChecker", "l/logging/logging_format_interpolation.py"),
        ("MagicValueChecker", "ext/magic_value_comparison/magic_value_comparison.py"),
        ("MatchStatementChecker", "b/bare_name_capture_pattern.py"),
        ("McCabeMethodChecker", "ext/mccabe/mccabe.py"),
        ("MethodArgsChecker", "m/missing/missing_timeout.py"),
        ("MisdesignChecker", "t/too/too_many_positional_arguments.py"),
        (
            "MisplacedComparisonConstantChecker",
            "ext/comparison_placement/misplaced_comparison_constant.py",
        ),
        ("ModifiedIterationChecker", "m/modified_iterating.py"),
        (
            "MultipleTypesChecker",
            "ext/redefined_variable_type/redefined_variable_type.py",
        ),
        ("NameChecker", "i/invalid/invalid_name.py"),
        ("NestedMinMaxChecker", "n/nested_min_max.py"),
        ("NoSelfUseChecker", "ext/no_self_use/no_self_use.py"),
        (
            "NonAsciiNameChecker",
            "n/non_ascii_name_class/non_ascii_name_class_attribute.py",
        ),
        ("NotChecker", "u/unnecessary/unnecessary_negation.py"),
        (
            "OverlappingExceptionsChecker",
            "ext/overlapping_exceptions/overlapping_exceptions.py",
        ),
        ("PassChecker", "u/unnecessary/unnecessary_pass.py"),
        ("PrivateImportChecker", "ext/private_import/private_import.py"),
        ("RecommendationChecker", "u/use/use_maxsplit_arg.py"),
        ("RedefinedLoopNameChecker", "ext/redefined_loop_name/redefined_loop_name.py"),
        ("RefactoringChecker", "c/consider/consider_using_with.py"),
        ("RepeatedIteratorLoopChecker", "l/looping_iterator.py"),
        ("SetMembershipChecker", "ext/set_membership/use_set_membership.py"),
        ("SpecialMethodsChecker", "u/unexpected_special_method_signature.py"),
        ("StdlibChecker", "u/unspecified_encoding_py38.py"),
        ("StringConstantChecker", "i/implicit/implicit_str_concat.py"),
        ("StringFormatChecker", "b/bad_string_format_type.py"),
        ("ThreadingChecker", "u/useless/useless_with_lock.py"),
        ("TypeChecker", "u/unexpected_keyword_arg.py"),
        ("TypingChecker", "ext/typing/redundant_typehint_argument_py310.py"),
        ("UnicodeChecker", "u/unicode/unicode_bidi_early_return.py"),
        ("UnsupportedVersionChecker", "u/unsupported/unsupported_version_for_final.py"),
        ("VariablesChecker", "u/undefined/undefined_variable.py"),
        ("WhileChecker", "ext/while_used/while_used.py"),
    ],
)
def test_bench_one_checker(
    benchmark: BenchmarkFixture, checker: str, path: str
) -> None:
    """Lint the biggest functional test of a checker with only that checker enabled.

    The test file was picked once and is fixed: a pull request making a test
    bigger must not change what its checker's benchmark measures.

    Shows which checker got slower, where the other benchmarks only show that
    linting did. The test's own configuration is used, like in the functional
    tests, and the messages are checked against the ones the test expects from
    this checker.
    """
    source = FUNCTIONAL_DIR / path
    test_file = FunctionalTestFile(str(source.parent), source.name)
    test = OneCheckerTest(test_file, _checker_messages()[checker])
    test.setUp()
    benchmark(test.lint)
    # Messages that cannot be disabled, like 'syntax-error', are left out.
    expected, actual = (
        Counter({key: n for key, n in counter.items() if key[1] in test.messages})
        for counter in (test._get_expected()[0], test._get_actual()[0])
    )
    assert actual == expected, test.error_msg_for_unequal_messages(actual, expected, [])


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
