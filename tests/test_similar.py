# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import os
import re
import warnings
from io import StringIO
from os.path import abspath, dirname, join
from pathlib import Path
from typing import TextIO

import pytest

from pylint.reporters.text import TextReporter
from pylint.testutils._run import _Run as Run
from pylint.testutils.reporter_for_tests import GenericTestReporter
from pylint.testutils.utils import _patch_streams

HERE = abspath(dirname(__file__))
DATA = join(HERE, "regrtest_data", "duplicate_code")
CLEAN_PATH = re.escape(dirname(dirname(__file__)) + os.path.sep)


class TestSymilarCodeChecker:
    def _runtest(self, args: list[str], code: int) -> None:
        """Runs the tests and sees if output code is as expected."""
        out = StringIO()
        pylint_code = self._run_pylint(args, out=out)
        output = out.getvalue()
        msg = f"expected output status {code}, got {pylint_code}"
        if output is not None:
            msg = f"{msg}. Below pylint output: \n{output}"
        assert pylint_code == code, msg

    @staticmethod
    def _run_pylint(args: list[str], out: TextIO) -> int:
        """Runs pylint with a patched output."""
        args += [
            "--persistent=no",
            "--enable=astroid-error",
            # Enable functionality that will build another ast
            "--ignore-imports=y",
            "--ignore-signatures=y",
        ]
        with _patch_streams(out):
            with pytest.raises(SystemExit) as cm:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    Run(args)
            return int(cm.value.code)

    @staticmethod
    def _clean_paths(output: str) -> str:
        """Normalize path to the tests directory."""
        output = re.sub(CLEAN_PATH, "", output, flags=re.MULTILINE)
        return output.replace("\\", "/")

    def _test_output(self, args: list[str], expected_output: str) -> None:
        """Tests if the output of a pylint run is as expected."""
        out = StringIO()
        self._run_pylint(args, out=out)
        actual_output = self._clean_paths(out.getvalue())
        actual_output_stripped = actual_output.strip()
        expected_output = self._clean_paths(expected_output)
        assert expected_output.strip() in actual_output_stripped
        assert "Fatal error" not in actual_output_stripped

    def test_min_similarity_lines_zero_disables_checker(self) -> None:
        """Setting min-similarity-lines to 0 disables the checker instead of crashing.

        Regression test for https://github.com/pylint-dev/pylint/issues/11625.
        """
        path = join(DATA, "raw_strings_all")
        self._runtest(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--min-similarity-lines=0",
            ],
            code=0,
        )

    def test_duplicate_code_raw_strings_all(self) -> None:
        """Test similar lines in 3 similar files."""
        path = join(DATA, "raw_strings_all")
        expected_output = "Similar lines in 3 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            expected_output=expected_output,
        )

    @pytest.mark.needs_two_cores
    def test_duplicate_code_parallel(self) -> None:
        path = join(DATA, "raw_strings_all")
        expected_output = "Similar lines in 3 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
                "--jobs=2",
            ],
            expected_output=expected_output,
        )

    @pytest.mark.parametrize("order", [("one", "two"), ("two", "one")])
    def test_duplicate_code_does_not_depend_on_file_order(
        self, tmp_path: Path, order: tuple[str, str]
    ) -> None:
        """A chunk repeated in one file must not hide a longer repeat."""
        chunk = "beta = call(2\n)\ndelta = call(4)\nomega = call(5)\n"
        (tmp_path / "one.py").write_text(
            f"{chunk}first = 1\nsecond = 2\nalpha = call(1)\n{chunk}last = 9\nend = 10\n",
            encoding="utf-8",
        )
        (tmp_path / "two.py").write_text(
            f"other = 0\nalpha = call(1)\n{chunk}last = 9\nstop = 11\n",
            encoding="utf-8",
        )
        self._test_output(
            [
                *(str(tmp_path / f"{name}.py") for name in order),
                "--disable=all",
                "--enable=duplicate-code",
                "--min-similarity-lines=4",
            ],
            expected_output="alpha = call(1)",
        )

    def test_duplicate_code_raw_strings_disable_file(self) -> None:
        """Tests disabling duplicate-code at the file level in a single file."""
        path = join(DATA, "raw_strings_disable_file")
        expected_output = "Similar lines in 2 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            expected_output=expected_output,
        )

    def test_duplicate_code_raw_strings_disable_file_double(self) -> None:
        """Tests disabling duplicate-code at the file level in two files."""
        path = join(DATA, "raw_strings_disable_file_double")
        self._runtest(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            code=0,
        )

    def test_duplicate_code_raw_strings_disable_line_two(self) -> None:
        """Tests disabling duplicate-code at a line at the begin of a piece of similar code."""
        path = join(DATA, "raw_strings_disable_line_begin")
        expected_output = "Similar lines in 2 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            expected_output=expected_output,
        )

    def test_duplicate_code_raw_strings_disable_line_disable_all(self) -> None:
        """Tests disabling duplicate-code with all similar lines disabled per line."""
        path = join(DATA, "raw_strings_disable_line_disable_all")
        self._runtest(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            code=0,
        )

    def test_duplicate_code_raw_strings_disable_line_middle(self) -> None:
        """Tests disabling duplicate-code at a line in the middle of a piece of similar code."""
        path = join(DATA, "raw_strings_disable_line_middle")
        self._runtest(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            code=0,
        )

    def test_duplicate_code_raw_strings_disable_line_end(self) -> None:
        """Tests disabling duplicate-code at a line at the end of a piece of similar code."""
        path = join(DATA, "raw_strings_disable_line_end")
        expected_output = "Similar lines in 2 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            expected_output=expected_output,
        )

    def test_duplicate_code_raw_strings_disable_scope(self) -> None:
        """Tests disabling duplicate-code at an inner scope level."""
        path = join(DATA, "raw_strings_disable_scope")
        expected_output = "Similar lines in 2 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            expected_output=expected_output,
        )

    def test_duplicate_code_raw_strings_disable_scope_double(self) -> None:
        """Tests disabling duplicate-code at an inner scope level in two files."""
        path = join(DATA, "raw_strings_disable_scope_double")
        self._runtest(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            code=0,
        )

    def test_duplicate_code_raw_strings_disable_scope_function(self) -> None:
        """Tests disabling duplicate-code at an inner scope level with another scope with
        similarity.
        """
        path = join(DATA, "raw_strings_disable_scope_second_function")
        expected_output = "Similar lines in 2 files"
        self._test_output(
            [
                path,
                "--disable=all",
                "--enable=duplicate-code",
                "--ignore-imports=no",
                "--ignore-signatures=no",
                "--min-similarity-lines=4",
            ],
            expected_output=expected_output,
        )

    def test_ignore_imports(self) -> None:
        """Tests enabling ignore-imports works correctly."""
        path = join(DATA, "ignore_imports")
        self._runtest(
            [path, "-e=duplicate-code", "-d=unused-import,C", "--ignore-imports=y"],
            code=0,
        )

    @staticmethod
    def test_useless_suppression() -> None:
        """Tests that duplicate code and useless-suppression work well together."""
        path = join(DATA, "useless_suppression")
        pylint_output = StringIO()
        reporter = TextReporter(pylint_output)
        runner = Run(
            [
                path,
                "-e=duplicate-code, useless-suppression",
                "-d=missing-module-docstring, unused-import",
            ],
            reporter=reporter,
            exit=False,
        )
        assert not runner.linter.stats.by_msg

    @staticmethod
    @pytest.mark.xfail(
        reason="duplicate-code is attributed to the last checked module, see #2368",
        strict=True,
    )
    def test_duplicate_code_module_attribution() -> None:
        """R0801 should be attributed to a module with duplicates, not the last-checked one.

        Regression test for https://github.com/pylint-dev/pylint/issues/2368
        """
        path = join(DATA, "2368")
        reporter = GenericTestReporter()
        # Pass files explicitly with the unrelated module last, so that current_name
        # points to a file without duplication when close() fires.
        Run(
            [
                join(path, "databaselib.py"),
                join(path, "projectlib.py"),
                join(path, "xmlgen.py"),
                "--disable=all",
                "--enable=duplicate-code",
                "--min-similarity-lines=4",
            ],
            reporter=reporter,
            exit=False,
        )
        messages = reporter.messages
        assert messages, "Expected at least one R0801 message"
        for msg in messages:
            assert msg.symbol == "duplicate-code"
            # The message text contains "=={module_name}:[start:end]" for each
            # involved module. The message's own .module must be one of them,
            # but not the unrelated module.
            involved = re.findall(r"==(\S+?):\[", msg.msg)
            assert msg.module in involved, (
                f"R0801 attributed to {msg.module!r} which is not in "
                f"the involved modules {involved}"
            )

    def test_conditional_imports(self) -> None:
        """Tests enabling ignore-imports with conditional imports works correctly."""
        path = join(DATA, "ignore_conditional_imports")
        expected_output = "==ignore_conditional_imports.file_one:[2:4]"
        self._test_output(
            [
                path,
                "-e=duplicate-code",
                "-d=unused-import,C",
                "--ignore-imports=y",
                "--min-similarity-lines=1",
            ],
            expected_output=expected_output,
        )

    @pytest.mark.needs_two_cores
    def test_duplicate_code_same_filename_parallel(self, tmp_path: Path) -> None:
        """Duplicate code across same-named files in parallel mode keeps distinct paths
        and reports on a duplicated module instead of the last clean file.

        Regression test for https://github.com/pylint-dev/pylint/issues/2145.
        """
        block = "".join(f"VAR_{i} = {i}\n" for i in range(6))
        paths = []
        for folder, filename, content in (
            ("dir_a", "the_file.py", block),
            ("dir_b", "the_file.py", block),
            ("dir_c", "other.py", "CLEAN = 1\n"),
        ):
            subdir = tmp_path / folder
            subdir.mkdir()
            filepath = subdir / filename
            filepath.write_text(content, encoding="utf-8")
            paths.append(str(filepath))

        out = StringIO()
        self._run_pylint(
            [
                *paths,
                "--disable=all",
                "--enable=duplicate-code",
                "--min-similarity-lines=4",
                "--jobs=2",
            ],
            out=out,
        )
        output = out.getvalue()
        assert "************* Module the_file" in output
        assert "************* Module other" not in output
        assert f"=={paths[0]}:[0:6]" in output
        assert f"=={paths[1]}:[0:6]" in output
