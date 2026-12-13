# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Check format checker helper functions."""

import os
import re
import tempfile
import tokenize

import astroid

from pylint import lint, reporters
from pylint.checkers.base.basic_checker import BasicChecker
from pylint.checkers.format import FormatChecker
from pylint.checkers.strings import StringConstantChecker
from pylint.testutils import CheckerTestCase, MessageTest, _tokenize_str


class TestSuperfluousParentheses(CheckerTestCase):
    CHECKER_CLASS = FormatChecker

    def testCheckKeywordParensHandlesValidCases(self) -> None:
        cases = [
            "if foo:",
            "if foo():",
            "if (x and y) or z:",
            "assert foo()",
            "assert ()",
            "if (1, 2) in (3, 4):",
            "if (a or b) in c:",
            "return (x for x in x)",
            "if (x for x in x):",
            "for x in (x for x in x):",
            "not (foo or bar)",
            "not (foo or bar) and baz",
            "return [x for x in (3 if 1 else [4])]",
            "return (x for x in ((3, 4) if 2 > 1 else (5, 6)))",
        ]
        with self.assertNoMessages():
            for code in cases:
                self.checker._check_keyword_parentheses(_tokenize_str(code), 0)

    def testCheckKeywordParensHandlesUnnecessaryParens(self) -> None:
        cases = [
            (MessageTest("superfluous-parens", line=1, args="if"), "if (foo):", 0),
            (
                MessageTest("superfluous-parens", line=1, args="if"),
                "if ((foo, bar)):",
                0,
            ),
            (
                MessageTest("superfluous-parens", line=1, args="if"),
                "if (foo(bar)):",
                0,
            ),
            (MessageTest("superfluous-parens", line=1, args="not"), "not (foo)", 0),
            (
                MessageTest("superfluous-parens", line=1, args="not"),
                "if not (foo):",
                1,
            ),
            (
                MessageTest("superfluous-parens", line=1, args="if"),
                "if (not (foo)):",
                0,
            ),
            (
                MessageTest("superfluous-parens", line=1, args="not"),
                "if (not (foo)):",
                2,
            ),
            (
                MessageTest("superfluous-parens", line=1, args="for"),
                "for (x) in (1, 2, 3):",
                0,
            ),
            (
                MessageTest("superfluous-parens", line=1, args="if"),
                "if (1) in (1, 2, 3):",
                0,
            ),
        ]
        for msg, code, offset in cases:
            with self.assertAddsMessages(msg):
                self.checker._check_keyword_parentheses(_tokenize_str(code), offset)

    def testNoSuperfluousParensWalrusOperatorIf(self) -> None:
        """Parenthesis change the meaning of assignment in the walrus operator
        and so are not always superfluous:
        """
        cases = [
            ("if (odd := is_odd(i))\n"),
            ("not (foo := 5)\n"),
        ]
        for code in cases:
            with self.assertNoMessages():
                self.checker.process_tokens(_tokenize_str(code))

    def testPositiveSuperfluousParensWalrusOperatorIf(self) -> None:
        """Test positive superfluous parens cases with the walrus operator."""
        cases = [
            (
                MessageTest("superfluous-parens", line=1, args="if"),
                "if ((x := y)):\n",
            ),
            (
                MessageTest("superfluous-parens", line=1, args="not"),
                "if not ((x := y)):\n",
            ),
        ]
        for msg, code in cases:
            with self.assertAddsMessages(msg):
                self.checker.process_tokens(_tokenize_str(code))

    def testCheckIfArgsAreNotUnicode(self) -> None:
        cases = [("if (foo):", 0), ("assert (1 == 1)", 0)]

        for code, offset in cases:
            self.checker._check_keyword_parentheses(_tokenize_str(code), offset)
            got = self.linter.release_messages()
            assert isinstance(got[-1].args, str)

    def testFuturePrintStatementWithoutParensWarning(self) -> None:
        code = """from __future__ import print_function
print('Hello world!')
"""
        tree = astroid.parse(code)
        with self.assertNoMessages():
            self.checker.process_module(tree)
            self.checker.process_tokens(_tokenize_str(code))

    def testKeywordParensFalsePositive(self) -> None:
        code = "if 'bar' in (DICT or {}):"
        with self.assertNoMessages():
            self.checker._check_keyword_parentheses(_tokenize_str(code), start=2)


class TestCheckSpace(CheckerTestCase):
    CHECKER_CLASS = FormatChecker

    def test_encoding_token(self) -> None:
        """Make sure the encoding token doesn't change the checker's behavior.

        _tokenize_str doesn't produce an encoding token, but
        reading a file does
        """
        with self.assertNoMessages():
            encoding_token = tokenize.TokenInfo(
                tokenize.ENCODING, "utf-8", (0, 0), (0, 0), ""
            )
            tokens = [
                encoding_token,
                *_tokenize_str("if (\n        None):\n    pass\n"),
            ]
            self.checker.process_tokens(tokens)


def test_disable_global_option_end_of_line() -> None:
    """Test for issue with disabling tokenizer messages
    that extend beyond the scope of the ast tokens.
    """
    file_ = tempfile.NamedTemporaryFile("w", delete=False)
    with file_:
        file_.write("""
1
    """)
    # pylint: disable = too-many-try-statements
    try:
        linter = lint.PyLinter()
        checker = BasicChecker(linter)
        linter.register_checker(checker)
        args = linter._arguments_manager._parse_command_line_configuration(
            [file_.name, "-d", "pointless-statement"]
        )
        myreporter = reporters.CollectingReporter()
        linter.set_reporter(myreporter)
        linter.check(args)
        assert not myreporter.messages
    finally:
        os.remove(file_.name)


class TestIgnorePatternInLongLines(CheckerTestCase):
    CHECKER_CLASS = FormatChecker

    def test_ignore_pattern_in_long_lines(self) -> None:
        self.checker.linter.config.max_line_length = 20
        self.checker.linter.config.ignore_pattern_in_long_lines = re.compile(
            r"\s*# type: ignore"
        )
        cases = [
            "x = '12345'            # type: ignore",
            "x = '12345678901234'   # type: ignore",
        ]
        with self.assertNoMessages():
            for code in cases:
                self.checker.process_tokens(_tokenize_str(code + "\n"))

    def test_ignore_pattern_in_long_lines_still_catches_too_long_code(self) -> None:
        self.checker.linter.config.max_line_length = 20
        self.checker.linter.config.ignore_pattern_in_long_lines = re.compile(
            r"\s*# type: ignore"
        )
        cases = [
            (
                MessageTest("line-too-long", line=1, args=(26, 20)),
                "x = '12345678901234567890'  # type: ignore",
            ),
            (
                MessageTest("line-too-long", line=1, args=(38, 20)),
                "x = '12345'            # other: ignore",
            ),
        ]
        for msg, code in cases:
            with self.assertAddsMessages(msg):
                self.checker.process_tokens(_tokenize_str(code + "\n"))


class TestIgnoredToolPragmas(CheckerTestCase):
    CHECKER_CLASS = FormatChecker

    def test_trailing_tool_pragma_not_counted(self) -> None:
        """Trailing pragmas from other tools do not count toward the length."""
        self.checker.linter.config.max_line_length = 20
        self.checker.linter.config.ignore_pattern_in_long_lines = None
        cases = [
            "x = '12345'  # type: ignore",
            "x = '12345'  # type: ignore[assignment]",
            "x = '12345'  # pyright: ignore",
            "x = '12345'  # pyright: ignore[reportGeneralTypeIssues]",
            "x = '12345'  # noqa",
            "x = '12345'  # noqa: E501, RUF001",
            "x = '12345'  # pragma: no cover",
            "x = '12345'  # pragma: no branch",
            "x = '123'  # noqa: E501  # pragma: no cover",
        ]
        with self.assertNoMessages():
            for code in cases:
                self.checker.process_tokens(_tokenize_str(code + "\n"))

    def test_trailing_tool_pragma_still_catches_too_long_code(self) -> None:
        """Code that is too long on its own is still reported, discounting the
        pragma when computing the reported length.
        """
        self.checker.linter.config.max_line_length = 20
        self.checker.linter.config.ignore_pattern_in_long_lines = None
        cases = [
            (
                MessageTest("line-too-long", line=1, args=(26, 20)),
                "x = '12345678901234567890'  # noqa",
            ),
            (
                # A word that only looks like a pragma is left untouched.
                MessageTest("line-too-long", line=1, args=(36, 20)),
                "x = '12345'  # noqal is not a pragma",
            ),
        ]
        for msg, code in cases:
            with self.assertAddsMessages(msg):
                self.checker.process_tokens(_tokenize_str(code + "\n"))


class TestIsCallParen(CheckerTestCase):
    """Tests for ``StringConstantChecker._is_call_paren`` and ``_is_parenthesized``.

    A call's parentheses must not count as the explicit grouping that
    makes an implicit string concatenation deliberate (#10371).
    """

    CHECKER_CLASS = StringConstantChecker

    @staticmethod
    def _paren_index(code: str) -> tuple[list[tokenize.TokenInfo], int]:
        tokens = _tokenize_str(code)
        for i, tok in enumerate(tokens):
            if tok.type == tokenize.OP and tok.string == "(":
                return tokens, i
        raise AssertionError(f"no parenthesis in {code!r}")

    def test_call_parens(self) -> None:
        for code in [
            'print("a" "b")',
            'funcs[0]("a" "b")',
            'get_func()("a" "b")',
            '{print}("a" "b")',
            '"callable"("a" "b")',
            '1("a" "b")',
        ]:
            tokens, paren_index = self._paren_index(code)
            assert self.checker._is_call_paren(paren_index, tokens), code

    def test_grouping_parens(self) -> None:
        for code in [
            'x = ("a" "b")',
            'return ("a" "b")',
            '("a" "b")',
        ]:
            tokens, paren_index = self._paren_index(code)
            assert not self.checker._is_call_paren(paren_index, tokens), code

    def test_is_parenthesized_without_preceding_token(self) -> None:
        tokens = _tokenize_str('"a" "b"')
        assert not self.checker._is_parenthesized(0, tokens)
