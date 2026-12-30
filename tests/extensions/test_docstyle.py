# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests the docstyle checker on code that has no source file."""

import astroid

from pylint.extensions import docstyle
from pylint.interfaces import HIGH
from pylint.testutils import CheckerTestCase, MessageTest


class TestDocStringStyleWithoutFile(CheckerTestCase):
    """The quotes of a docstring are read from the source file, which may not exist."""

    CHECKER_CLASS = docstyle.DocStringStyleChecker

    def test_bad_quotes_skipped_without_file(self) -> None:
        function = astroid.extract_node("""
        def function():
            '''Docstring with single quotes.'''
        """)
        function.root().file = None
        with self.assertNoMessages():
            self.checker.visit_functiondef(function)

    def test_first_line_empty_still_reported_without_file(self) -> None:
        function = astroid.extract_node('''
        def function():
            """
            Docstring starting with a new line."""
        ''')
        function.root().file = None
        with self.assertAddsMessages(
            MessageTest(
                "docstring-first-line-empty",
                node=function,
                args=("function",),
                confidence=HIGH,
                line=2,
                col_offset=0,
                end_line=2,
                end_col_offset=12,
            )
        ):
            self.checker.visit_functiondef(function)
