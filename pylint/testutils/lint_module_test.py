# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Errors to fix: remove a line once the file is clean for it
# pyright: reportOptionalOperand=false

from __future__ import annotations

import csv
import operator
import platform
import sys
import tempfile
from collections import Counter
from io import StringIO
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

import pytest
from _pytest.config import Config

from pylint import checkers
from pylint.config.config_initialization import _config_initialization
from pylint.lint import PyLinter
from pylint.lint.fixer import fix_files, read_source, write_source
from pylint.message import Applicability
from pylint.message.message import Message
from pylint.reporters import BaseReporter
from pylint.testutils.constants import _EXPECTED_RE, _OPERATORS

# need to import from functional.test_file to avoid cyclic import
from pylint.testutils.functional.test_file import (
    FunctionalTestFile,
    NoFileError,
    parse_python_version,
)
from pylint.testutils.output_line import OutputLine
from pylint.testutils.reporter_for_tests import FunctionalTestReporter

if TYPE_CHECKING:
    import _csv

    from pytest_remaster import GoldenMaster
MessageCounter = Counter[tuple[int, str]]

PYLINTRC = Path(__file__).parent / "testing_pylintrc"


class _TestDialect(csv.excel):
    """Dialect of the expected output files of the functional tests."""

    delimiter = ":"
    lineterminator = "\n"


csv.register_dialect("test", _TestDialect)


class LintModuleTest:
    maxDiff = None

    def __init__(
        self, test_file: FunctionalTestFile, config: Config | None = None
    ) -> None:
        _test_reporter = FunctionalTestReporter()
        self._linter = PyLinter()
        self._linter.config.persistent = 0
        checkers.initialize(self._linter)

        # See if test has its own .rc file, if so we use that one
        rc_file: Path | str = PYLINTRC
        try:
            rc_file = test_file.option_file
            self._linter.disable("suppressed-message")
            self._linter.disable("locally-disabled")
            self._linter.disable("useless-suppression")
            # Like in the default configuration, so that every fix is tested
            self._linter.set_option("unsafe-fixes", True)
        except NoFileError:
            pass

        self._test_file = test_file
        try:
            args = [test_file.source]
        except NoFileError:
            # If we're still raising NoFileError the actual source file doesn't exist
            args = [""]
        if config and config.getoption("minimal_messages_config"):
            with self._open_source_file() as f:
                messages_to_enable = {msg[1] for msg in self.get_expected_messages(f)}
                # Always enable fatal errors
                messages_to_enable.add("astroid-error")
                messages_to_enable.add("fatal")
                messages_to_enable.add("syntax-error")
            args.extend(["--disable=all", f"--enable={','.join(messages_to_enable)}"])

        # Add testoptions
        self._linter._arg_parser.add_argument(
            "--min_pyver", type=parse_python_version, default=(2, 5)
        )
        self._linter._arg_parser.add_argument(
            "--max_pyver", type=parse_python_version, default=(4, 0)
        )
        self._linter._arg_parser.add_argument(
            "--min_pyver_end_position", type=parse_python_version, default=(3, 8)
        )
        self._linter._arg_parser.add_argument(
            "--requires", type=lambda s: [i.strip() for i in s.split(",")], default=[]
        )
        self._linter._arg_parser.add_argument(
            "--except_implementations",
            type=lambda s: [i.strip() for i in s.split(",")],
            default=[],
        )
        self._linter._arg_parser.add_argument(
            "--exclude_platforms",
            type=lambda s: [i.strip() for i in s.split(",")],
            default=[],
        )
        self._linter._arg_parser.add_argument(
            "--exclude_from_minimal_messages_config", default=False
        )

        # A functional test is about the interpreter running it, as its version
        # specific expected outputs show, not about the 'requires-python' of
        # whichever pyproject.toml is closest to the working directory.
        _config_initialization(
            self._linter,
            args_list=args,
            config_file=rc_file,
            reporter=_test_reporter,
            py_version_from_requires_python=False,
        )

        self._check_end_position = (
            sys.version_info >= self._linter.config.min_pyver_end_position
        )

        self._config = config

    def setUp(self) -> None:
        if self._should_be_skipped_due_to_version():
            pytest.skip(
                f"Test cannot run with Python {sys.version.split(' ', maxsplit=1)[0]}."
            )
        missing = []
        for requirement in self._linter.config.requires:
            try:
                __import__(requirement)
            except ImportError:
                missing.append(requirement)
        if missing:
            pytest.skip(f"Requires {','.join(missing)} to be present.")
        except_implementations = self._linter.config.except_implementations
        if except_implementations:
            if platform.python_implementation() in except_implementations:
                msg = "Test cannot run with Python implementation %r"
                pytest.skip(msg % platform.python_implementation())
        excluded_platforms = self._linter.config.exclude_platforms
        if excluded_platforms:
            if sys.platform.lower() in excluded_platforms:
                pytest.skip(f"Test cannot run on platform {sys.platform!r}")
        if (
            self._config
            and self._config.getoption("minimal_messages_config")
            and self._linter.config.exclude_from_minimal_messages_config
        ):
            pytest.skip("Test excluded from --minimal-messages-config")

    def runTest(self, golden_master: GoldenMaster | None = None) -> None:
        """Check the expected messages and the output in the .txt file.

        Pass the ``golden_master`` fixture of pytest-remaster (installed with
        ``pylint[testutils]``) to check the output as a golden master:
        ``pytest --remaster`` then rewrites the .txt files that are outdated,
        even when the expected messages are wrong too.
        """
        if golden_master is None:
            self._runTest()
            return
        actual_messages, actual_output = self._lint()
        try:
            # The output is checked first so that ``--remaster`` rewrites it even
            # when the messages are wrong, then both are fixed in a single run.
            self._check_golden_master(actual_output, golden_master)
        finally:
            self._check_expected_messages(actual_messages, actual_output)

    def _should_be_skipped_due_to_version(self) -> bool:
        return (  # type: ignore[no-any-return]
            sys.version_info < self._linter.config.min_pyver
            or sys.version_info > self._linter.config.max_pyver
        )

    def __str__(self) -> str:
        return f"{self._test_file.base} ({self.__class__.__module__}.{self.__class__.__name__})"

    @staticmethod
    def get_expected_messages(stream: TextIO) -> MessageCounter:
        """Parses a file and get expected messages.

        :param stream: File-like input stream.
        :type stream: enumerable
        :returns: A dict mapping line,msg-symbol tuples to the count on this line.
        :rtype: dict
        """
        messages: MessageCounter = Counter()
        for i, line in enumerate(stream):
            match = _EXPECTED_RE.search(line)
            if match is None:
                continue
            line = match.group("line")
            if line is None:
                lineno = i + 1
            elif line.startswith(("+", "-")):
                lineno = i + 1 + int(line)
            else:
                lineno = int(line)

            version = match.group("version")
            op = match.group("op")
            if version:
                required = parse_python_version(version)
                if not _OPERATORS[op](sys.version_info, required):
                    continue

            for msg_id in match.group("msgs").split(","):
                messages[lineno, msg_id.strip()] += 1
        return messages

    @staticmethod
    def multiset_difference(
        expected_entries: MessageCounter,
        actual_entries: MessageCounter,
    ) -> tuple[MessageCounter, dict[tuple[int, str], int]]:
        """Takes two multisets and compares them.

        A multiset is a dict with the cardinality of the key as the value.
        """
        missing = expected_entries.copy()
        missing.subtract(actual_entries)
        unexpected = {}
        for key, value in list(missing.items()):
            if value <= 0:
                missing.pop(key)
                if value < 0:
                    unexpected[key] = -value
        return missing, unexpected

    def _open_expected_file(self) -> TextIO:
        try:
            return open(self._test_file.expected_output, encoding="utf-8")
        except FileNotFoundError:
            return StringIO("")

    def _open_source_file(self) -> TextIO:
        if self._test_file.base == "invalid_encoded_data":
            return open(self._test_file.source, encoding="utf-8")
        if "latin1" in self._test_file.base:
            return open(self._test_file.source, encoding="latin1")
        return open(self._test_file.source, encoding="utf8")

    def _get_expected_output(self) -> list[OutputLine]:
        with self._open_expected_file() as f:
            return [
                OutputLine.from_csv(row, self._check_end_position)
                for row in csv.reader(f, "test")
            ]

    def _get_actual(self) -> tuple[MessageCounter, list[OutputLine]]:
        messages: list[Message] = self._linter.reporter.messages
        messages.sort(key=lambda m: (m.line, m.symbol, m.msg))
        received_msgs: MessageCounter = Counter()
        received_output_lines = []
        for msg in messages:
            assert (
                msg.symbol != "fatal"
            ), f"Pylint analysis failed because of '{msg.msg}'"
            received_msgs[msg.line, msg.symbol] += 1
            received_output_lines.append(
                OutputLine.from_msg(msg, self._check_end_position)
            )
        return received_msgs, received_output_lines

    def _runTest(self) -> None:
        __tracebackhide__ = True  # pylint: disable=unused-variable
        actual_output = self.check_messages()
        expected_output = self._get_expected_output()
        assert expected_output == actual_output, self.error_msg_for_unequal_output(
            expected_output, actual_output
        )

    def error_msg_for_unequal_messages(
        self,
        actual_messages: MessageCounter,
        expected_messages: MessageCounter,
        actual_output: list[OutputLine],
    ) -> str:
        msg = [f'Wrong message(s) raised for "{Path(self._test_file.source).name}":']
        missing, unexpected = self.multiset_difference(
            expected_messages, actual_messages
        )
        if missing:
            msg.append("\nExpected in testdata:")
            msg.extend(  # pragma: no cover
                f" {msg[0]:3}: {msg[1]} (times {times})"
                for msg, times in sorted(missing.items())
            )
        if unexpected:
            msg.append("\nUnexpected in testdata:")
            msg.extend(
                f" {msg[0]:3}: {msg[1]} (times {times})"
                for msg, times in sorted(unexpected.items())
            )
        error_msg = "\n".join(msg)
        if self._config and self._config.getoption("verbose") > 0:
            error_msg += "\n\nActual pylint output for this file:\n"
            error_msg += "\n".join(str(o) for o in actual_output)
        return error_msg

    def error_msg_for_unequal_output(
        self,
        expected_lines: list[OutputLine],
        received_lines: list[OutputLine],
    ) -> str:
        missing = set(expected_lines) - set(received_lines)
        unexpected = set(received_lines) - set(expected_lines)
        error_msg = f'Wrong output for "{Path(self._test_file.expected_output).name}":'
        sort_by_line_number = operator.attrgetter("lineno")
        if missing:
            error_msg += "\n- Missing lines:\n"
            for line in sorted(missing, key=sort_by_line_number):
                error_msg += f"{line}\n"
        if unexpected:
            error_msg += "\n- Unexpected lines:\n"
            for line in sorted(unexpected, key=sort_by_line_number):
                error_msg += f"{line}\n"
            error_msg += (
                "\nPass the 'golden_master' fixture of pytest-remaster to 'runTest()'"
                " and 'pytest --remaster' will update the expected output.\n\n"
                "Here's the updated text in the meantime:\n"
            )
            expected_csv = StringIO()
            writer = csv.writer(expected_csv, dialect="test")
            for line in sorted(received_lines, key=sort_by_line_number):
                self.safe_write_output_line(writer, line)
            error_msg += expected_csv.getvalue()
        return error_msg

    def safe_write_output_line(self, writer: _csv.Writer, line: OutputLine) -> None:
        """Write an OutputLine to the CSV writer, handling UnicodeEncodeError."""
        try:
            writer.writerow(line.to_csv())
        except UnicodeEncodeError:
            writer.writerow(
                [
                    BaseReporter.reencode_output_after_unicode_error(s)
                    for s in line.to_csv()
                ]
            )

    def check_messages(self) -> list[OutputLine]:
        """Run linter, verify message counts, return actual output lines."""
        __tracebackhide__ = True  # pylint: disable=unused-variable
        actual_messages, actual_output = self._lint()
        self._check_expected_messages(actual_messages, actual_output)
        return actual_output

    def _lint(self) -> tuple[MessageCounter, list[OutputLine]]:
        self._linter.check([self._test_file.source])
        return self._get_actual()

    def _check_expected_messages(
        self, actual_messages: MessageCounter, actual_output: list[OutputLine]
    ) -> None:
        __tracebackhide__ = True  # pylint: disable=unused-variable
        with self._open_source_file() as f:
            expected_messages = self.get_expected_messages(f)
        assert (
            expected_messages == actual_messages
        ), self.error_msg_for_unequal_messages(
            actual_messages, expected_messages, actual_output
        )

    def get_fixed_source(self) -> str:
        """Return the source code after ``pylint --fix``, or an empty string when
        the fixes of the messages change nothing.

        The fixes are applied to a copy of the test file, until nothing changes.
        Call it after ``check_messages``.
        """
        fixes = [m.fix for m in self._linter.reporter.messages if m.fix is not None]
        if not fixes:
            return ""
        allowed = {Applicability.SAFE}
        if self._linter.config.unsafe_fixes:
            allowed.add(Applicability.UNSAFE)
        source, encoding = read_source(self._test_file.source)
        with tempfile.TemporaryDirectory() as directory:
            copy = str(Path(directory) / Path(self._test_file.source).name)
            write_source(copy, source, encoding)
            summary = fix_files(self._linter, [copy], allowed)
            fixed_source, _ = read_source(copy)
        assert not summary.broken, f"The fixes produced invalid code: {summary.broken}"
        assert not summary.not_converged, "The fixes did not converge"
        if fixed_source == source:
            return ""
        # The expected file is read with universal newlines
        return fixed_source.replace("\r\n", "\n")

    def serialize_output(self, output: list[OutputLine]) -> str:
        """Serialize OutputLine list to CSV string."""
        buf = StringIO()
        writer = csv.writer(buf, dialect="test")
        for line in output:
            self.safe_write_output_line(writer, line)
        return buf.getvalue()

    def _check_golden_master(
        self, actual_output: list[OutputLine], golden_master: GoldenMaster
    ) -> None:
        __tracebackhide__ = True  # pylint: disable=unused-variable
        hint = self._why_not_remastered(actual_output)
        if hint:
            # pylint: disable-next=import-outside-toplevel
            from pytest_remaster import GoldenMaster

            golden_master = GoldenMaster(remaster=False)
        try:
            golden_master.check(
                actual_output,
                self._test_file.expected_output,
                serializer=self.serialize_output,
                # The version file (``<test>.312.txt``) is picked by
                # FunctionalTestFile, since it applies to every later version
                # too. An output that differs on one implementation goes in
                # ``<test>.pypy.txt`` or ``<test>.312.pypy.txt``.
                dimensions={"implementation": platform.python_implementation().lower()},
            )
        except pytest.fail.Exception as exc:
            if not hint:
                raise
            pytest.fail(f"{exc}\n{hint}", pytrace=False)

    def _why_not_remastered(self, output: list[OutputLine]) -> str:
        """Explain why the expected output must not be rewritten, if it must not."""
        expected_output = Path(self._test_file.expected_output)
        # Plugins may give an absolute filename, then ``base`` is a path too
        base = Path(self._test_file.base).name
        current = "".join(str(v) for v in sys.version_info[:2])
        if self._test_file.expected_output_is_fallback:
            return (
                f"{expected_output.name} is the expected output of an older Python"
                " version, so it is not remastered from this one. Record this"
                f" version's output in {base}.{current}.txt, or remaster"
                " with the Python version the file was written for."
            )
        if not output and expected_output.name != f"{base}.txt":
            return (
                f"The output is now empty, but deleting {expected_output.name} would"
                " make this version read another file: empty it by hand instead."
            )
        return ""
