# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Errors to fix: remove a line once the file is clean for it
# pyright: reportAttributeAccessIssue=false

"""Python code format's checker.

By default, try to follow Guido's style guide :

https://www.python.org/doc/essays/styleguide/

Some parts of the process_token method is based from The Tab Nanny std module.
"""

from __future__ import annotations

import itertools
import math
import re
import tokenize
from collections import Counter
from decimal import Decimal, DecimalTuple
from functools import reduce
from re import Match
from typing import TYPE_CHECKING, Literal, NamedTuple

from astroid import nodes

from pylint.checkers import BaseRawFileChecker, BaseTokenChecker
from pylint.checkers.utils import only_required_for_messages
from pylint.constants import WarningScope
from pylint.interfaces import HIGH
from pylint.typing import MessageDefinitionTuple
from pylint.utils.pragma_parser import OPTION_PO, PragmaParserError, parse_pragma

if TYPE_CHECKING:
    from pylint.lint import PyLinter


# Trailing pragmas from other tooling, discounted from line length like Pylint's own (see #10172).
_IGNORED_PRAGMA_RGX = re.compile(
    r"[ \t]*#[ \t]*"
    r"(?:"
    r"type:[ \t]*ignore(?:\[[^\]\n]*\])?"  # mypy
    r"|pyright:[ \t]*ignore(?:\[[^\]\n]*\])?"  # pyright
    r"|noqa\b(?::[ \t\w,]*)?"  # flake8 / ruff
    r"|pragma:[ \t]*no[ \t]?(?:cover|branch)"  # coverage.py
    r")"
)

_KEYWORD_TOKENS = {
    "assert",
    "del",
    "elif",
    "except",
    "for",
    "if",
    "in",
    "not",
    "raise",
    "return",
    "while",
    "yield",
    "with",
    "=",
    ":=",
}
_JUNK_TOKENS = {tokenize.COMMENT, tokenize.NL}

# Pre-compiled patterns for underscore grouping validation in integer literals.
_GROUPING_PATTERNS: dict[str, re.Pattern[str]] = {
    "hex": re.compile(r"^0[a-zA-Z]_?[0-9a-fA-F]{1,4}(_[0-9a-fA-F]{4})*$"),
    "binary": re.compile(r"^0[a-zA-Z]_?[01]{1,4}(_[01]{4})*$"),
    "octal": re.compile(r"^0[a-zA-Z]_?[0-7]{1,3}(_[0-7]{3})*$"),
    "decimal": re.compile(r"^[0-9]{1,3}(_[0-9]{3})*$"),
}


def _is_consecutive_digit_run(digits: str) -> bool:
    """Is ``digits`` a run like ``1234567``, ``1234567890`` or ``987654321``?

    Such a literal is usually a seed or a placeholder whose shape is what the
    reader recognizes, and grouping it hides that shape. The run climbs or falls
    by one digit at each step; an ascending run may end on ``0`` after ``9``,
    like the top row of a keyboard.
    """
    steps = {
        (int(after) - int(before)) % 10 for before, after in itertools.pairwise(digits)
    }
    if steps == {1}:
        return "90" not in digits[:-1]
    return steps == {9} and "09" not in digits


# Pattern for PEP 515 underscore grouping in float literals (with optional
# fractional part and exponent).
_FLOAT_UNDERSCORE_PATTERN: re.Pattern[str] = re.compile(
    r"^\d{1,3}(_\d{3})*\.?(\d{3}(_\d{3})*(_\d{1,2})?|\d*)([eE]-?\d{0,3}(_\d{3})*)?$"
)
# A float literal written in exponent form, e.g. "0.0000013e-23". Hex
# literals ("0x1e4") can't match: the pattern has no room for the prefix.
_EXPONENT_LITERAL: re.Pattern[str] = re.compile(
    r"^(?:\d[\d_]*)?(?:\.[\d_]*)?[eE](?P<exponent>[-+]?[\d_]+)$"
)
_NOTATION_STYLES: frozenset[str] = frozenset(
    {"scientific", "engineering", "underscore"}
)


class _NumberContext(NamedTuple):
    """Per-literal state shared by bad-float-notation branch handlers."""

    line_num: int
    start: tuple[int, int]
    string: str
    value: float
    dec_number: Decimal
    scientific: bool
    engineering: bool
    pep515: bool
    has_exponent: bool
    has_underscore: bool


def _decimal_g_format(value: Decimal, precision: int) -> str:
    """Format a Decimal like a g-specifier without float precision loss.

    We avoid ``float(value)`` because it silently rounds numbers with more
    than ~15 significant digits, producing wrong suggestions.  Instead we
    use Decimal's own fixed-point format and strip trailing zeros manually.
    This also side-steps Decimal's g-format quirk of preserving its internal
    exponent (e.g. ``Decimal('1E+1')`` formatting as ``'1e+1'``).
    """
    abs_val = abs(value)
    # Precondition: digit-counting via ``int(abs_val)`` only matches the
    # intended precision when the integer part has at least one digit.
    assert abs_val >= 1
    int_digits = len(str(int(abs_val)))
    dec_places = max(precision - int_digits, 0)
    result = format(value, f".{dec_places}f")
    if "." in result:
        result = result.rstrip("0").rstrip(".")
    return result


class NumberFormatterHelper:

    @classmethod
    def standardize(
        cls,
        dec_number: Decimal,
        scientific: bool = True,
        engineering: bool = True,
        pep515: bool = True,
        has_underscore: bool = False,
    ) -> str:
        """Build a notation-alternative suggestion list from a Decimal literal.

        Only emits scientific / engineering / underscore-grouping forms.
        Precision concerns (overflow, underflow, >15 sig figs) are handled
        by ``precision_suggestion``.

        When the original literal already used underscore grouping, the
        scientific / engineering mantissas are grouped too — preserving the
        user's choice rather than silently flattening it.
        """
        dec_tuple = dec_number.as_tuple()
        number = float(dec_number)
        # float64 guarantees only 15 significant digits; cap suggestions
        # to avoid implying false precision.
        sig_figs = min(len(dec_tuple.digits), 15)

        suggested: set[str] = set()
        if scientific:
            suggested.add(
                cls.to_standard_scientific_notation(
                    dec_number, sig_figs, dec_tuple, has_underscore=has_underscore
                )
            )
        if engineering:
            suggested.add(
                cls.to_standard_engineering_notation(
                    dec_number, sig_figs, dec_tuple, has_underscore=has_underscore
                )
            )
        if pep515:
            # Round to 15 sig figs so underscore suggestion doesn't imply
            # more precision than float can represent.
            rounded = float(f"{number:.15g}") if len(dec_tuple.digits) > 15 else number
            s = cls.to_standard_underscore_grouping(rounded)
            if s is not None:
                suggested.add(s)
            elif not suggested:
                # pep515-only mode and the number is too large for
                # underscore grouping — fall back to scientific notation.
                suggested.add(
                    cls.to_standard_scientific_notation(
                        dec_number, sig_figs, dec_tuple, has_underscore=has_underscore
                    )
                )
        return "' or '".join(sorted(suggested))

    @classmethod
    def precision_suggestion(
        cls,
        original_string: str,
        value: float,
        force_grouping: bool = False,
    ) -> str:
        """Build a precision-alternative suggestion list.

        For overflow/underflow the runtime equivalent (``math.inf`` / ``0.0``)
        is offered alongside ``decimal.Decimal(...)``. For literals that float
        rounds (>15 sig figs but finite nonzero) the rounded ``repr`` is
        offered instead — but skipped when it equals the source, so the user
        doesn't see the same string suggested back. The ``repr`` mantissa
        keeps underscore grouping when the source literal used it, or when
        ``force_grouping`` is set.
        """
        suggested: set[str] = {cls.to_decimal_suggestion(original_string)}
        if math.isinf(value):
            suggested.add("math.inf")
        elif value == 0:
            suggested.add("0.0")
        else:
            # Precision loss only: the built-in representation is Python's
            # shortest round-trip decimal, exactly what float stores at runtime.
            rounded = repr(value)
            if "_" in original_string or force_grouping:
                rounded = cls._regroup(rounded)
            if rounded != original_string.lower():
                suggested.add(rounded)
        return "' or '".join(sorted(suggested))

    @classmethod
    def to_standard_scientific_notation(
        cls,
        dec_number: Decimal,
        sig_figs: int,
        dec_tuple: DecimalTuple | None = None,
        has_underscore: bool = False,
    ) -> str:
        if not dec_number:
            return "0.0"
        if dec_number.is_infinite():
            return "math.inf"

        exponent = dec_number.adjusted()

        if exponent == 0:
            base_str = _decimal_g_format(dec_number, sig_figs)
            if "." not in base_str:
                base_str += ".0"
            if has_underscore:
                base_str = cls._regroup(base_str)
            return base_str

        # Compute base by shifting the decimal tuple instead of dividing
        if dec_tuple is None:
            dec_tuple = dec_number.as_tuple()
        base_value = Decimal(
            (dec_tuple.sign, dec_tuple.digits, -len(dec_tuple.digits) + 1)
        )
        base_str = _decimal_g_format(base_value, sig_figs)

        if "." not in base_str and "e" not in base_str.lower():
            base_str += ".0"
        if has_underscore:
            base_str = cls._regroup(base_str)

        return f"{base_str}e{exponent}"

    @classmethod
    def to_standard_engineering_notation(
        cls,
        dec_number: Decimal,
        sig_figs: int,
        dec_tuple: DecimalTuple | None = None,
        has_underscore: bool = False,
    ) -> str:
        if not dec_number:
            return "0.0"
        if dec_number.is_infinite():
            return "math.inf"

        exponent = dec_number.adjusted()

        # Round exponent down to nearest multiple of 3.
        # Python's % always returns non-negative for positive divisor,
        # so this works for both positive and negative exponents.
        exp_value = exponent - (exponent % 3)

        # Compute base by shifting the decimal tuple instead of dividing,
        # which avoids 'localcontext()' overhead and handles extreme exponents.
        if dec_tuple is None:
            dec_tuple = dec_number.as_tuple()
        shift = exponent - exp_value
        base_value = Decimal(
            (dec_tuple.sign, dec_tuple.digits, -len(dec_tuple.digits) + 1 + shift)
        )

        # Use at least 3 significant digits to prevent g-format from switching
        # to scientific notation (engineering base is always < 1000).
        precision = max(sig_figs, 3)
        base_str = _decimal_g_format(base_value, precision)

        if "." not in base_str and "e" not in base_str.lower():
            base_str += ".0"
        if has_underscore:
            base_str = cls._regroup(base_str)

        if exp_value != 0:
            return f"{base_str}e{exp_value}"
        return base_str

    @classmethod
    def to_standard_underscore_grouping(cls, number: float) -> str | None:
        if math.isinf(number):
            return "math.inf"
        number_str = str(number)
        if "e" in number_str or "E" in number_str:
            number_str = format(Decimal(number_str), "f")
        if "." not in number_str:
            number_str += ".0"
        int_part, dec_part = number_str.split(".")
        # For very large or very small expanded numbers, underscore
        # grouping isn't useful — let scientific/engineering handle it.
        # 15 digits means at most 5 groups of 3, e.g. '0.000_000_000_000_002'
        # or '100_000_000_000_000.0'. Beyond that it's less readable than
        # scientific notation.
        if len(int_part) > 15 or len(dec_part) > 15:
            return None
        return f"{cls._group_right(int_part)}.{cls._group_left(dec_part)}"

    @staticmethod
    def to_decimal_suggestion(original_string: str) -> str:
        clean = original_string.replace("_", "")
        return f'decimal.Decimal("{clean}")'

    @classmethod
    def to_standard_non_decimal_grouping(
        cls, string: str, group_size: int, prefix_length: int = 2
    ) -> str:
        clean = string.replace("_", "")
        prefix = clean[:prefix_length].lower() if prefix_length else ""
        digits = clean[prefix_length:]
        if len(digits) <= group_size:
            return f"{prefix}{digits}"
        return f"{prefix}{cls._group_right(digits, group_size)}"

    @staticmethod
    def _group_right(s: str, size: int = 3) -> str:
        """Group digits with underscores from the right: '1234567' -> '1_234_567'."""
        # s cannot be a negative number as tokenization separates the unary operator
        remainder = len(s) % size
        parts = [s[:remainder]] if remainder else []
        for i in range(remainder, len(s), size):
            parts.append(s[i : i + size])
        return "_".join(parts)

    @staticmethod
    def _group_left(s: str, size: int = 3) -> str:
        """Group digits with underscores from the left: '123456' -> '123_456'."""
        parts = []
        for i in range(0, len(s), size):
            parts.append(s[i : i + size])
        return "_".join(parts)

    @classmethod
    def _regroup(cls, number_str: str) -> str:
        """Add PEP 515 underscore grouping to a decimal mantissa.

        Splits on the decimal point and an optional ``e``/``E`` exponent,
        groups the integer part from the right and the fractional part from
        the left.  Used to preserve the user's choice of underscore-separated
        notation when rebuilding scientific / engineering / ``repr`` output.
        """
        for marker in ("e", "E"):
            if marker in number_str:
                base, _, exp = number_str.partition(marker)
                return f"{cls._regroup(base)}{marker}{exp}"
        if "." in number_str:
            int_part, dec_part = number_str.split(".")
            return f"{cls._group_right(int_part)}.{cls._group_left(dec_part)}"
        return cls._group_right(number_str)


MSGS: dict[str, MessageDefinitionTuple] = {
    "C0301": (
        "Line too long (%s/%s)",
        "line-too-long",
        "Used when a line is longer than a given number of characters.",
    ),
    "C0302": (
        "Too many lines in module (%s/%s)",  # was W0302
        "too-many-lines",
        "Used when a module has too many lines, reducing its readability.",
    ),
    "C0303": (
        "Trailing whitespace",
        "trailing-whitespace",
        "Used when there is whitespace between the end of a line and the newline.",
    ),
    "C0304": (
        "Final newline missing",
        "missing-final-newline",
        "Used when the last line in a file is missing a newline.",
    ),
    "C0305": (
        "Trailing newlines",
        "trailing-newlines",
        "Used when there are trailing blank lines in a file.",
    ),
    "W0311": (
        "Bad indentation. Found %s %s, expected %s",
        "bad-indentation",
        "Used when an unexpected number of indentation's tabulations or "
        "spaces has been found.",
    ),
    "W0301": (
        "Unnecessary semicolon",  # was W0106
        "unnecessary-semicolon",
        'Used when a statement is ended by a semi-colon (";"), which '
        "isn't necessary (that's python, not C ;).",
    ),
    "C0321": (
        "More than one statement on a single line",
        "multiple-statements",
        "Used when more than one statement is found on the same line.",
        {"scope": WarningScope.NODE},
    ),
    "C0325": (
        "Unnecessary parens after %r keyword",
        "superfluous-parens",
        "Used when a single item in parentheses follows an if, for, or "
        "other keyword.",
    ),
    "C0327": (
        "Mixed line endings LF and CRLF",
        "mixed-line-endings",
        "Used when there are mixed (LF and CRLF) newline signs in a file.",
    ),
    "C0328": (
        "Unexpected line ending format. There is '%s' while it should be '%s'.",
        "unexpected-line-ending-format",
        "Used when there is different newline than expected.",
    ),
    "C0329": (
        "'%s' %s, and it should be written as '%s' instead",
        "bad-float-notation",
        "Emitted when a float literal is written in a non-standard notation. The "
        "three allowed notations above the threshold are the scientific notation, "
        "the engineering notation, and the underscore grouping notation defined in "
        "PEP 515. Rewriting a float is a matter of taste that reviewers legitimately "
        "disagree about, so this one is off by default. Integer literals are "
        "covered by 'bad-integer-notation' instead.",
        {"default_enabled": False},
    ),
    # C0330 is not free: it belonged to the deleted 'bad-continuation' and
    # reusing it would silently shadow that deletion record.
    "C0331": (
        "'%s' %s, and it should be written as '%s' instead",
        "bad-integer-notation",
        "Emitted when a large integer literal is a hard-to-read run of digits for "
        "lack of the underscore grouping defined in PEP 515, or when it groups its "
        "digits the wrong way. Applies to every base. Float literals are covered by "
        "'bad-float-notation' instead.",
    ),
    "C0332": (
        "'%s' %s, and it should be written as '%s' instead",
        "bad-float-precision",
        "Emitted when a float literal cannot be represented faithfully by "
        "float64: it overflows to infinity, underflows to zero, or has more "
        "significant digits than the ~15 digit float guarantee. Independent "
        "of the notation form checked by 'bad-float-notation'.",
    ),
}


def _last_token_on_line_is(tokens: TokenWrapper, line_end: int, token: str) -> bool:
    # Only an operator token counts. Since PEP 701 (Python 3.12) the text of an
    # f-string is its own FSTRING_MIDDLE token, so ``f"{b};" \`` ends the line
    # with a ``;`` that is string content, not a statement terminator.
    return (
        line_end > 0
        and tokens.token(line_end - 1) == token
        and tokens.type(line_end - 1) == tokenize.OP
    ) or (
        line_end > 1
        and tokens.token(line_end - 2) == token
        and tokens.type(line_end - 2) == tokenize.OP
        and tokens.type(line_end - 1) == tokenize.COMMENT
    )


class TokenWrapper:
    """A wrapper for readable access to token information."""

    def __init__(self, tokens: list[tokenize.TokenInfo]) -> None:
        self._tokens = tokens

    def token(self, idx: int) -> str:
        return self._tokens[idx][1]

    def type(self, idx: int) -> int:
        return self._tokens[idx][0]

    def start_line(self, idx: int) -> int:
        return self._tokens[idx][2][0]

    def start_col(self, idx: int) -> int:
        return self._tokens[idx][2][1]

    def line(self, idx: int) -> str:
        return self._tokens[idx][4]

    def __len__(self) -> int:
        return len(self._tokens)


class FormatChecker(BaseTokenChecker, BaseRawFileChecker):
    """Formatting checker.

    Checks for :
    * unauthorized constructions
    * strict indentation
    * line length
    """

    # configuration section name
    name = "format"
    # messages
    msgs = MSGS
    # configuration options
    # for available dict keys/values see the optik parser 'add_option' method
    options = (
        (
            "max-line-length",
            {
                "default": 100,
                "type": "int",
                "metavar": "<int>",
                "help": (
                    "Maximum number of characters on a single line. "
                    "Pylint's default of 100 is based on PEP 8's guidance that teams "
                    "may choose line lengths up to 99 characters."
                ),
            },
        ),
        (
            "ignore-long-lines",
            {
                "type": "regexp",
                "metavar": "<regexp>",
                "default": r"^\s*(# )?<?https?://\S+>?$",
                "help": (
                    "Regexp for a line that is allowed to be longer than the limit."
                ),
            },
        ),
        (
            "ignore-pattern-in-long-lines",
            {
                "type": "regexp",
                "metavar": "<regexp>",
                "default": None,
                "help": (
                    "Regexp for a part of a line that will not be counted when "
                    "calculating the line length."
                ),
            },
        ),
        (
            "single-line-if-stmt",
            {
                "default": False,
                "type": "yn",
                "metavar": "<y or n>",
                "help": (
                    "Allow the body of an if to be on the same "
                    "line as the test if there is no else."
                ),
            },
        ),
        (
            "single-line-class-stmt",
            {
                "default": False,
                "type": "yn",
                "metavar": "<y or n>",
                "help": (
                    "Allow the body of a class to be on the same "
                    "line as the declaration if body contains "
                    "single statement."
                ),
            },
        ),
        (
            "max-module-lines",
            {
                "default": 1000,
                "type": "int",
                "metavar": "<int>",
                "help": "Maximum number of lines in a module.",
            },
        ),
        (
            "indent-string",
            {
                "default": "    ",
                "type": "non_empty_string",
                "metavar": "<string>",
                "help": "String used as indentation unit. This is usually "
                '"    " (4 spaces) or "\\t" (1 tab).',
            },
        ),
        (
            "indent-after-paren",
            {
                "type": "int",
                "metavar": "<int>",
                "default": 4,
                "help": "Number of spaces of indent required inside a hanging "
                "or continued line.",
            },
        ),
        (
            "expected-line-ending-format",
            {
                "type": "choice",
                "metavar": "<empty or LF or CRLF>",
                "default": "",
                "choices": ["", "LF", "CRLF"],
                "help": (
                    "Expected format of line ending, "
                    "e.g. empty (any line ending), LF or CRLF."
                ),
            },
        ),
        (
            "integer-notation-threshold",
            {
                # A million: the point where a run of digits stops being
                # countable at a glance. Same switch point as '%g'.
                "default": 1_000_000,
                "type": "int",
                "metavar": "<int>",
                "help": (
                    "Threshold above which an integer literal is expected to group "
                    "its digits with PEP 515 underscores. Integers whose existing "
                    "grouping is wrong are flagged whatever their size."
                ),
            },
        ),
        (
            "ignored-integers",
            {
                "default": (),
                "type": "csv",
                "metavar": "<int>[,<int>...]",
                "help": (
                    "Integer values that 'bad-integer-notation' never flags, such as "
                    "well-known sentinels whose ungrouped digits are what readers "
                    "recognize. Values are compared whatever the base or grouping "
                    "used to write them, and without their sign: '2147483647' also "
                    "covers '0x7FFFFFFF' and '-2147483647'."
                ),
            },
        ),
        (
            "float-notation-threshold",
            {
                # default big enough to not trigger on pixel perfect web design
                # on big screen
                "default": "1e6",
                "type": "float",
                "metavar": "<float>",
                "help": (
                    "Threshold for float literals to be expected to be written "
                    "using the scientific, engineering or underscore notation."
                    " If the absolute value of a float literal is greater than this "
                    "value (or smaller than the inverse of this value for scientific "
                    "and engineering notation), it will be checked."
                ),
            },
        ),
        (
            "float-notation-style",
            {
                "type": "csv",
                "metavar": "<style[,style...]>",
                "default": (),
                "help": (
                    "Allowed notation styles for float literals above "
                    "'float-notation-threshold'. Comma-separated list of "
                    "'scientific', 'engineering', and/or 'underscore' "
                    "(PEP 515). Empty (default) accepts any of the three; "
                    "list a subset to restrict accepted forms."
                ),
            },
        ),
        (
            "float-notation-min-gain",
            {
                "default": 0,
                "type": "int",
                "metavar": "<int>",
                "help": (
                    "Number of characters a suggestion must save before a plain "
                    "float literal outside 'float-notation-threshold' is flagged. "
                    "0 (default) always flags it, for projects that want one "
                    "consistent notation. Raise it to 1 to only rewrite floats "
                    "when the rewrite is actually shorter, or higher to only catch "
                    "the big wins. Literals that already use a notation and use it "
                    "wrongly are flagged whatever this is set to."
                ),
            },
        ),
        (
            "allow-aligned-exponents",
            {
                "default": True,
                "type": "yn",
                "metavar": "<y or n>",
                "help": (
                    "Allow a float to keep a non-standard mantissa when another "
                    "float on the same statement shares its exponent. Writing a "
                    "value and its uncertainty on one exponent (1.3806488e-23 "
                    "alongside 0.0000013e-23) shows their relative precision at a "
                    "glance, and is deliberate rather than sloppy."
                ),
            },
        ),
        (
            "suggest-mantissa-underscore",
            {
                "default": False,
                "type": "yn",
                "metavar": "<y or n>",
                "help": (
                    "Always suggest PEP 515 underscore grouping in the mantissa "
                    "of scientific / engineering / repr replacements, even when "
                    "the source literal didn't use underscores. By default the "
                    "grouping is preserved only if the source already used it."
                ),
            },
        ),
    )

    def open(self) -> None:
        self._lines: dict[int, str] = {}
        self._visited_lines: dict[int, Literal[1, 2]] = {}
        # Physical line number -> exponents used by the float literals of the
        # statement that line belongs to. Rebuilt per module in process_tokens.
        self._statement_exponents: dict[int, Counter[int]] = {}
        if self.linter.is_message_enabled("bad-integer-notation"):
            try:
                self._ignored_integers = frozenset(
                    int(value.replace("_", ""), 0)
                    for value in self.linter.config.ignored_integers
                )
            except ValueError as exc:
                raise ValueError(
                    f"'ignored-integers' must be a list of integer literals, got "
                    f"{list(self.linter.config.ignored_integers)!r}."
                ) from exc
        if self.linter.is_message_enabled("bad-float-notation"):
            allowed_styles = set(self.linter.config.float_notation_style or ())
            unknown = allowed_styles - _NOTATION_STYLES
            if unknown:
                raise ValueError(
                    f"'float-notation-style' got unknown value(s) "
                    f"{sorted(unknown)!r}; expected any of "
                    f"{sorted(_NOTATION_STYLES)!r}."
                )
            # Empty list = accept any of the three styles.
            allowed_styles = allowed_styles or set(_NOTATION_STYLES)
            self.scientific_allowed = "scientific" in allowed_styles
            self.engineering_allowed = "engineering" in allowed_styles
            self.underscore_allowed = "underscore" in allowed_styles
            self.underscore_only = allowed_styles == {"underscore"}
            # ``scientific`` is the only style that makes sense at threshold 10
            # (e.g. 10 → 1.0e1). Engineering and underscore both want at least
            # 1000 since their canonical form needs three-digit groups.
            scientific_only = allowed_styles == {"scientific"}
            min_threshold = 10 if scientific_only else 1000
            if self.linter.config.float_notation_threshold < min_threshold:
                if scientific_only:
                    explanation = (
                        " when 'float-notation-style' restricts to 'scientific'"
                    )
                else:
                    explanation = ""
                raise ValueError(
                    f"'float-notation-threshold' must be at least "
                    f"{min_threshold}{explanation}, got "
                    f"{self.linter.config.float_notation_threshold}."
                )
            # Pre-format threshold strings used in messages.
            threshold = self.linter.config.float_notation_threshold
            dec_threshold = Decimal(str(threshold))
            self._threshold_str = NumberFormatterHelper.to_standard_scientific_notation(
                dec_threshold, len(dec_threshold.as_tuple().digits)
            )
            dec_close = Decimal(str(1 / threshold))
            self._close_to_zero_threshold_str = (
                NumberFormatterHelper.to_standard_scientific_notation(
                    dec_close, len(dec_close.as_tuple().digits)
                )
            )

    def new_line(self, tokens: TokenWrapper, line_end: int, line_start: int) -> None:
        """A new line has been encountered, process it if necessary."""
        if _last_token_on_line_is(tokens, line_end, ";"):
            self.add_message("unnecessary-semicolon", line=tokens.start_line(line_end))

        line_num = tokens.start_line(line_start)
        line = tokens.line(line_start)
        if tokens.type(line_start) not in _JUNK_TOKENS:
            self._lines[line_num] = line.split("\n")[0]
        self.check_lines(tokens, line_start, line, line_num)

    def process_module(self, node: nodes.Module) -> None:
        pass

    # pylint: disable-next = too-many-return-statements, too-many-branches
    def _check_keyword_parentheses(
        self, tokens: list[tokenize.TokenInfo], start: int
    ) -> None:
        """Check that there are not unnecessary parentheses after a keyword.

        Parens are unnecessary if there is exactly one balanced outer pair on a
        line and contains no commas (i.e. is not a tuple).

        Args:
        tokens: The entire list of Tokens.
        start: The position of the keyword in the token list.
        """
        # If the next token is not a paren, we're fine.
        if tokens[start + 1].string != "(":
            return
        if (
            tokens[start].string == "not"
            and start > 0
            and tokens[start - 1].string == "is"
        ):
            # If this is part of an `is not` expression, we have a binary operator
            # so the parentheses are not necessarily redundant.
            return
        found_and_or = False
        contains_walrus_operator = False
        walrus_operator_depth = 0
        contains_double_parens = 0
        depth = 0
        keyword_token = str(tokens[start].string)
        line_num = tokens[start].start[0]
        for i in range(start, len(tokens) - 1):
            token = tokens[i]

            # If we hit a newline, then assume any parens were for continuation.
            if token.type == tokenize.NL:
                return
            # Since the walrus operator doesn't exist below python3.8, the tokenizer
            # generates independent tokens
            if (
                token.string == ":="  # <-- python3.8+ path
                or token.string + tokens[i + 1].string == ":="
            ):
                contains_walrus_operator = True
                walrus_operator_depth = depth
            if token.string == "(":
                depth += 1
                if tokens[i + 1].string == "(":
                    contains_double_parens = 1
            elif token.string == ")":
                depth -= 1
                if depth:
                    if contains_double_parens and tokens[i + 1].string == ")":
                        # For walrus operators in `if (not)` conditions and comprehensions
                        if keyword_token in {"in", "if", "not"}:
                            continue
                        return
                    contains_double_parens -= 1
                    continue
                # ')' can't happen after if (foo), since it would be a syntax error.
                if tokens[i + 1].string in {":", ")", "]", "}", "in"} or tokens[
                    i + 1
                ].type in {tokenize.NEWLINE, tokenize.ENDMARKER, tokenize.COMMENT}:
                    if contains_walrus_operator and walrus_operator_depth - 1 == depth:
                        return
                    # The empty tuple () is always accepted.
                    if i == start + 2:
                        return
                    if found_and_or:
                        return
                    if keyword_token == "in":
                        # Parentheses around a tuple after ``in`` are required, so
                        # they were given a blanket pass in pull request #4948.
                        # Parentheses around a single literal (e.g. ``x in ("a")``)
                        # are still superfluous, so report only those and leave
                        # anything more complex untouched to avoid the false
                        # positives #4948 guarded against.
                        single_literal = i == start + 3 and tokens[start + 2].type in {
                            tokenize.STRING,
                            tokenize.NUMBER,
                        }
                        if not single_literal:
                            return
                    self.add_message(
                        "superfluous-parens", line=line_num, args=keyword_token
                    )
                return
            elif depth == 1:
                match token[1]:
                    case ",":
                        # This is a tuple, which is always acceptable.
                        return
                    case "and" | "or":
                        # 'and' and 'or' are the only boolean operators with lower precedence
                        # than 'not', so parens are only required when they are found.
                        found_and_or = True
                    case "yield":
                        # A yield inside an expression must always be in parentheses,
                        # quit early without error.
                        return
                    case "for":
                        # A generator expression always has a 'for' token in it, and
                        # the 'for' token is only legal inside parens when it is in a
                        # generator expression.  The parens are necessary here, so bail
                        # without an error.
                        return
                    case "else":
                        # A generator expression can have an 'else' token in it.
                        # We check the rest of the tokens to see if any problems occur after
                        # the 'else'.
                        if "(" in (i.string for i in tokens[i:]):
                            self._check_keyword_parentheses(tokens[i:], 0)
                        return

    def process_tokens(self, tokens: list[tokenize.TokenInfo]) -> None:
        """Process tokens and search for:

        - too long lines (i.e. longer than <max_chars>)
        - optionally bad construct (if given, bad_construct must be a compiled
          regular expression).
        """
        indents = [0]
        check_equal = False
        line_num = 0
        # Only pay for this when something will actually read it.
        self._statement_exponents = (
            self._map_statement_exponents(tokens)
            if self.linter.config.allow_aligned_exponents
            and self.linter.is_message_enabled("bad-float-notation")
            else {}
        )
        self._lines = {}
        self._visited_lines = {}
        self._last_line_ending: str | None = None
        last_blank_line_num = 0
        for idx, (tok_type, string, start, _, line) in enumerate(tokens):
            if start[0] != line_num:
                line_num = start[0]
                # A tokenizer oddity: if an indented line contains a multi-line
                # docstring, the line member of the INDENT token does not contain
                # the full line; therefore we check the next token on the line.
                if tok_type == tokenize.INDENT:
                    self.new_line(TokenWrapper(tokens), idx - 1, idx + 1)
                else:
                    self.new_line(TokenWrapper(tokens), idx - 1, idx)

            match tok_type:
                case tokenize.NEWLINE:
                    # a program statement, or ENDMARKER, will eventually follow,
                    # after some (possibly empty) run of tokens of the form
                    #     (NL | COMMENT)* (INDENT | DEDENT+)?
                    # If an INDENT appears, setting check_equal is wrong, and will
                    # be undone when we see the INDENT.
                    check_equal = True
                    self._check_line_ending(string, line_num)
                case tokenize.INDENT:
                    check_equal = False
                    self.check_indent_level(string, indents[-1] + 1, line_num)
                    indents.append(indents[-1] + 1)
                case tokenize.DEDENT:
                    # there's nothing we need to check here!  what's important is
                    # that when the run of DEDENTs ends, the indentation of the
                    # program statement (or ENDMARKER) that triggered the run is
                    # equal to what's left at the top of the indents stack
                    check_equal = True
                    if len(indents) > 1:
                        del indents[-1]
                case tokenize.NL:
                    if not line.strip("\r\n"):
                        last_blank_line_num = line_num
                case tokenize.COMMENT | tokenize.ENCODING:
                    pass
                case _:
                    # This is the first concrete token following a NEWLINE, so it
                    # must be the first token of the next program statement, or an
                    # ENDMARKER; the "line" argument exposes the leading white-space
                    # for this statement; in the case of ENDMARKER, line is an empty
                    # string, so will properly match the empty string with which the
                    # "indents" stack was seeded
                    if check_equal:
                        check_equal = False
                        self.check_indent_level(line, indents[-1], line_num)

            if tok_type == tokenize.NUMBER:
                self._check_number_notation(line_num, start, string)

            if string in _KEYWORD_TOKENS:
                self._check_keyword_parentheses(tokens, idx)

        line_num -= 1  # to be ok with "wc -l"
        if line_num > self.linter.config.max_module_lines:
            # Get the line where the too-many-lines (or its message id)
            # was disabled or default to 1.
            message_definition = self.linter.msgs_store.get_message_definitions(
                "too-many-lines"
            )[0]
            names = (message_definition.msgid, "too-many-lines")
            lineno = next(
                filter(None, (self.linter._pragma_lineno.get(name) for name in names)),
                1,
            )
            self.add_message(
                "too-many-lines",
                args=(line_num, self.linter.config.max_module_lines),
                line=lineno,
            )

        # See if there are any trailing lines.  Do not complain about empty
        # files like __init__.py markers.
        if line_num == last_blank_line_num and line_num > 0:
            self.add_message("trailing-newlines", line=line_num)

    def _map_statement_exponents(
        self, tokens: list[tokenize.TokenInfo]
    ) -> dict[int, Counter[int]]:
        """Map every physical line to the exponents used across its statement.

        A statement, not a line: ``tokenize`` emits NEWLINE only at the end of a
        logical line, so a call or a list spread over several physical lines
        shares one counter and its aligned literals still see each other.
        """
        per_line: dict[int, Counter[int]] = {}
        exponents: Counter[int] = Counter()
        number_lines: list[int] = []
        for token in tokens:
            if token.type == tokenize.NUMBER:
                match = _EXPONENT_LITERAL.match(token.string)
                if match:
                    exponents[int(match.group("exponent").replace("_", ""))] += 1
                number_lines.append(token.start[0])
            elif token.type == tokenize.NEWLINE:
                for number_line in number_lines:
                    per_line[number_line] = exponents
                exponents = Counter()
                number_lines = []
        return per_line

    def _has_aligned_sibling(self, line_num: int, exponent: str) -> bool:
        """Is another float on this statement written on the same exponent?"""
        exponents = self._statement_exponents.get(line_num)
        return exponents is not None and exponents[int(exponent)] > 1

    def _check_number_notation(
        self, line_num: int, start: tuple[int, int], string: str
    ) -> None:
        if string.endswith(("j", "J")):
            # Complex literals are not handled.
            return
        is_float = string[1:2].lower() not in ("x", "b", "o") and (
            "." in string or "e" in string or "E" in string
        )
        if is_float:
            if self.linter.is_message_enabled("bad-float-notation"):
                self._check_bad_float_notation(line_num, start, string)
            if self.linter.is_message_enabled("bad-float-precision"):
                self._check_bad_float_precision(line_num, start, string)
            return
        if not self.linter.is_message_enabled("bad-integer-notation"):
            return
        match string[1:2].lower():
            case "x":
                self._check_bad_integer_notation(
                    line_num, start, string, "hex", 4, "hex digits"
                )
            case "b":
                self._check_bad_integer_notation(
                    line_num, start, string, "binary", 4, "binary digits"
                )
            case "o":
                self._check_bad_integer_notation(
                    line_num, start, string, "octal", 3, "octal digits"
                )
            case _:
                self._check_bad_integer_notation(
                    line_num, start, string, "decimal", 3, "digits", 0
                )

    def _check_bad_float_notation(
        self, line_num: int, start: tuple[int, int], string: str
    ) -> None:
        has_exponent = "e" in string or "E" in string
        has_underscore = "_" in string
        clean = string.replace("_", "")
        value = float(clean)

        # Fast path: plain literal in the allowed threshold band — the bulk
        # of real-world literals. Skip the Decimal/sig_figs/loses-value
        # machinery since no message would fire anyway.
        if not (has_exponent or has_underscore):
            threshold = self.linter.config.float_notation_threshold
            abs_value = abs(value)
            if abs_value < threshold and (
                self.underscore_only or abs_value >= 1 / threshold
            ):
                return

        dec_number = Decimal(clean)
        ctx = _NumberContext(
            line_num=line_num,
            start=start,
            string=string,
            value=value,
            dec_number=dec_number,
            scientific=self.scientific_allowed,
            engineering=self.engineering_allowed,
            pep515=self.underscore_allowed,
            has_exponent=has_exponent,
            has_underscore=has_underscore,
        )

        if not dec_number:
            self._handle_zero_literal(ctx)
            return
        if not (has_exponent or has_underscore):
            self._handle_plain_threshold(ctx)
            return
        if has_exponent:
            self._handle_exponent_form(ctx)
        else:
            self._handle_underscore_form(ctx)

    def _emit_bad_notation(
        self, ctx: _NumberContext, reason: str, apply_min_gain: bool = False
    ) -> None:
        # Group the mantissa with underscores when the source already did,
        # or when ``suggest-mantissa-underscore`` is set. Sources that mix
        # exponent + underscore are excluded either way: pylint flags the
        # mix itself, so suggesting back a still-mixed mantissa would be
        # circular.
        force_grouping = self.linter.config.suggest_mantissa_underscore
        is_mixed = ctx.has_underscore and ctx.has_exponent
        suggestion = NumberFormatterHelper.standardize(
            ctx.dec_number,
            ctx.scientific,
            ctx.engineering,
            ctx.pep515,
            has_underscore=(ctx.has_underscore or force_grouping) and not is_mixed,
        )
        if suggestion == ctx.string.lower():
            return
        # A literal that isn't attempting any notation yet is only worth
        # rewriting if the rewrite pays for itself; 'float-notation-min-gain'
        # says by how much. 0 disables the trade-off and always rewrites.
        min_gain = self.linter.config.float_notation_min_gain
        if apply_min_gain and min_gain > 0:
            shortest = min(len(form) for form in suggestion.split("' or '"))
            if len(ctx.string) - shortest < min_gain:
                return
        self.add_message(
            "bad-float-notation",
            line=ctx.line_num,
            col_offset=ctx.start[1],
            end_lineno=ctx.line_num,
            end_col_offset=ctx.start[1] + len(ctx.string),
            args=(ctx.string, reason, suggestion),
            confidence=HIGH,
        )

    def _handle_zero_literal(self, ctx: _NumberContext) -> None:
        """Flag zero literals written in non-canonical form (0e10, 00.0, 0.00)."""
        # Zero is below any threshold and 1/threshold comparisons are
        # meaningless for it, so it gets its own dedicated path.
        if ctx.string not in {"0.0", "0."}:
            self._emit_bad_notation(ctx, "is an unconventional zero literal")

    def _handle_plain_threshold(self, ctx: _NumberContext) -> None:
        """Flag plain literals (no exponent, no underscore) outside the threshold
        band.
        """
        # A literal in the allowed band already returned from the fast path in
        # _check_bad_float_notation, so it is out of band by the time it lands here.
        threshold = self.linter.config.float_notation_threshold
        abs_value = abs(ctx.value)
        under_threshold = abs_value < threshold
        if under_threshold:
            self._emit_bad_notation(
                ctx,
                f"is smaller than {self._close_to_zero_threshold_str}",
                apply_min_gain=True,
            )
        else:
            self._emit_bad_notation(
                ctx, f"is at least {self._threshold_str}", apply_min_gain=True
            )

    def _handle_exponent_form(self, ctx: _NumberContext) -> None:
        """Check exponent literals against the allowed scientific/engineering forms."""
        if ctx.has_underscore:
            self._emit_bad_notation(ctx, "has exponent and underscore at the same time")
            return
        if not self.scientific_allowed and not self.engineering_allowed:
            # Only ``underscore`` is accepted, but the literal uses an exponent.
            self._emit_bad_notation(
                ctx, "uses exponent notation instead of underscore grouping"
            )
            return
        base_as_str, exponent_as_str = ctx.string.lower().split("e")
        base = float(base_as_str)
        sci_form_ok = 1 <= base < 10
        eng_form_ok = 1 <= base < 1000 and int(exponent_as_str) % 3 == 0
        if (self.scientific_allowed and sci_form_ok) or (
            self.engineering_allowed and eng_form_ok
        ):
            return  # at least one allowed form accepts the literal
        if self.linter.config.allow_aligned_exponents and self._has_aligned_sibling(
            ctx.line_num, exponent_as_str
        ):
            # A value and its uncertainty share an exponent so the reader can
            # see their relative precision; the odd mantissa is the point.
            return
        # Pick reason wording: scientific phrasing when scientific is allowed
        # but engineering isn't; engineering phrasing otherwise (covers
        # engineering-only, scientific+engineering, or all three allowed).
        if self.scientific_allowed and not self.engineering_allowed:
            self._emit_bad_notation(
                ctx,
                (
                    f"has a base, '{base_as_str}', that is not strictly less than 10"
                    if base == 10
                    else f"has a base, '{base_as_str}', that is not between 1 and 10"
                ),
            )
            return
        self._emit_bad_notation(
            ctx,
            (
                f"has an exponent '{exponent_as_str}' that is not a multiple of 3"
                if 1 <= base < 1000
                else (
                    f"has a base, '{base_as_str}', that is not strictly less than 1000"
                    if base == 1000
                    else f"has a base, '{base_as_str}', that is not between 1 and 1000"
                )
            ),
        )

    def _handle_underscore_form(self, ctx: _NumberContext) -> None:
        """Check underscore literals (no exponent) for PEP 515 grouping."""
        if not self.underscore_allowed:
            # Pick wording from the most permissive remaining allowed style:
            # engineering when allowed, otherwise scientific.
            self._emit_bad_notation(
                ctx,
                (
                    "has underscores instead of scientific notation"
                    if self.scientific_allowed and not self.engineering_allowed
                    else "has underscores instead of engineering notation"
                ),
            )
            return
        if not _FLOAT_UNDERSCORE_PATTERN.match(ctx.string):
            self._emit_bad_notation(ctx, "has non-standard underscore grouping")

    def _check_bad_float_precision(
        self, line_num: int, start: tuple[int, int], string: str
    ) -> None:
        """Flag float literals that float64 can't represent faithfully."""
        # Fast path: plain literals with at most 15 digits — float64 keeps
        # them exactly, no overflow/underflow possible without an exponent.
        if "e" not in string and "E" not in string:
            if sum(c.isdigit() for c in string) <= 15:
                return
        clean = string.replace("_", "")
        value = float(clean)
        dec_number = Decimal(clean)
        # Round-trip predicate: float represents the literal faithfully when,
        # and only when, ``str(float)`` parses back to the same Decimal value.
        # That covers overflow, underflow and precision loss in one check.
        if Decimal(str(value)) == dec_number:
            return
        if math.isinf(value):
            reason = "overflows to infinity in float"
        elif value == 0:
            reason = "underflows to zero in float"
        else:
            sig_figs = len(dec_number.as_tuple().digits)
            reason = (
                f"has {sig_figs} significant digits,"
                " more than float can represent exactly"
            )
        suggestion = NumberFormatterHelper.precision_suggestion(
            string,
            value,
            force_grouping=self.linter.config.suggest_mantissa_underscore,
        )
        self.add_message(
            "bad-float-precision",
            line=line_num,
            col_offset=start[1],
            end_lineno=line_num,
            end_col_offset=start[1] + len(string),
            args=(string, reason, suggestion),
            confidence=HIGH,
        )

    def _check_bad_integer_notation(
        self,
        line_num: int,
        start: tuple[int, int],
        string: str,
        pattern_key: str,
        group_size: int,
        group_name: str,
        prefix_length: int = 2,
    ) -> None:
        has_underscore = "_" in string
        value = int(string.replace("_", ""), 0)
        if value in self._ignored_integers:
            return
        if value == 0 and pattern_key == "decimal" and string != "0":
            # Plain int that evaluates to zero but isn't the canonical form
            # ('00', '000', '0_0', ...). Prefixed zeros ('0x00', '0b00') can
            # be intentional padding so we don't flag them.
            self.add_message(
                "bad-integer-notation",
                line=line_num,
                col_offset=start[1],
                end_lineno=line_num,
                end_col_offset=start[1] + len(string),
                args=(string, "is an unconventional zero literal", "0"),
                confidence=HIGH,
            )
            return
        if has_underscore:
            if not _GROUPING_PATTERNS[pattern_key].match(string):
                suggestion = NumberFormatterHelper.to_standard_non_decimal_grouping(
                    string, group_size, prefix_length
                )
                self.add_message(
                    "bad-integer-notation",
                    line=line_num,
                    col_offset=start[1],
                    end_lineno=line_num,
                    end_col_offset=start[1] + len(string),
                    args=(
                        string,
                        f"has underscores that are not grouping {group_name} by {group_size}",
                        suggestion,
                    ),
                    confidence=HIGH,
                )
        elif value >= self.linter.config.integer_notation_threshold and not (
            pattern_key == "decimal" and _is_consecutive_digit_run(string)
        ):
            dec_threshold = Decimal(self.linter.config.integer_notation_threshold)
            threshold_str = NumberFormatterHelper.to_standard_scientific_notation(
                dec_threshold, len(dec_threshold.as_tuple().digits)
            )
            suggestion = NumberFormatterHelper.to_standard_non_decimal_grouping(
                string, group_size, prefix_length
            )
            self.add_message(
                "bad-integer-notation",
                line=line_num,
                col_offset=start[1],
                end_lineno=line_num,
                end_col_offset=start[1] + len(string),
                args=(
                    string,
                    f"is at least {threshold_str}",
                    suggestion,
                ),
                confidence=HIGH,
            )

    def _check_line_ending(self, line_ending: str, line_num: int) -> None:
        # check if line endings are mixed
        if self._last_line_ending is not None:
            # line_ending == "" indicates a synthetic newline added at
            # the end of a file that does not, in fact, end with a
            # newline.
            if line_ending and line_ending != self._last_line_ending:
                self.add_message("mixed-line-endings", line=line_num)

        self._last_line_ending = line_ending

        # check if line ending is as expected
        expected = self.linter.config.expected_line_ending_format
        if expected:
            # reduce multiple \n\n\n\n to one \n
            line_ending = reduce(lambda x, y: x + y if x != y else x, line_ending, "")
            line_ending = "LF" if line_ending == "\n" else "CRLF"
            if line_ending != expected:
                self.add_message(
                    "unexpected-line-ending-format",
                    args=(line_ending, expected),
                    line=line_num,
                )

    @only_required_for_messages("multiple-statements")
    def visit_default(self, node: nodes.NodeNG) -> None:
        """Check the node line number and check it if not yet done."""
        if not node.is_statement:
            return
        if not node.root().pure_python:
            return
        prev_sibl = node.previous_sibling()
        if prev_sibl is not None:
            prev_line = prev_sibl.fromlineno
        elif isinstance(
            node.parent, nodes.Try
        ) and self._is_first_node_in_else_finally_body(node, node.parent):
            prev_line = self._infer_else_finally_line_number(node, node.parent)
        elif isinstance(node.parent, nodes.Module):
            prev_line = 0
        else:
            prev_line = node.parent.statement().fromlineno
        line = node.fromlineno
        assert line, node
        if prev_line == line and self._visited_lines.get(line) != 2:
            self._check_multi_statement_line(node, line)
            return
        if line in self._visited_lines:
            return
        try:
            tolineno = node.blockstart_tolineno
        except AttributeError:
            tolineno = node.tolineno
        assert tolineno, node
        lines: list[str] = []
        for line in range(line, tolineno + 1):  # noqa: B020
            self._visited_lines[line] = 1
            try:
                lines.append(self._lines[line].rstrip())
            except KeyError:
                lines.append("")

    def _is_first_node_in_else_finally_body(
        self, node: nodes.NodeNG, parent: nodes.Try
    ) -> bool:
        if parent.orelse and node == parent.orelse[0]:
            return True
        if parent.finalbody and node == parent.finalbody[0]:
            return True
        return False

    def _infer_else_finally_line_number(
        self, node: nodes.NodeNG, parent: nodes.Try
    ) -> int:
        last_line_of_prev_block = 0
        if node in parent.finalbody and parent.orelse:
            last_line_of_prev_block = parent.orelse[-1].tolineno
        elif parent.handlers and parent.handlers[-1].body:
            last_line_of_prev_block = parent.handlers[-1].body[-1].tolineno
        elif parent.body:
            last_line_of_prev_block = parent.body[-1].tolineno

        return last_line_of_prev_block + 1 if last_line_of_prev_block else 0

    def _check_multi_statement_line(self, node: nodes.NodeNG, line: int) -> None:
        """Check for lines containing multiple statements."""
        match node:
            case nodes.With():
                # Do not warn about multiple nested context managers in with statements.
                return
            case nodes.NodeNG(
                parent=nodes.If(orelse=[])
            ) if self.linter.config.single_line_if_stmt:
                return
            case nodes.NodeNG(
                parent=nodes.ClassDef(body=[_])
            ) if self.linter.config.single_line_class_stmt:
                return
            case nodes.Expr(
                parent=nodes.FunctionDef() | nodes.ClassDef(),
                value=nodes.Const(value=value),
            ) if (
                value is Ellipsis
            ):
                # Functions stubs and class with ``Ellipsis`` as body are exempted.
                return

        self.add_message("multiple-statements", node=node, confidence=HIGH)
        self._visited_lines[line] = 2

    def check_trailing_whitespace_ending(self, line: str, i: int) -> None:
        """Check that there is no trailing white-space."""
        # exclude \f (formfeed) from the rstrip
        stripped_line = line.rstrip("\t\n\r\v ")
        if line[len(stripped_line) :] not in ("\n", "\r\n"):
            self.add_message(
                "trailing-whitespace",
                line=i,
                col_offset=len(stripped_line),
                confidence=HIGH,
            )

    def check_line_length(self, line: str, i: int, checker_off: bool) -> None:
        """Check that the line length is less than the authorized value."""
        max_chars = self.linter.config.max_line_length
        ignore_long_line = self.linter.config.ignore_long_lines
        line = line.rstrip()
        if len(line) > max_chars and not ignore_long_line.search(line):
            if checker_off:
                self.linter.add_ignored_message("line-too-long", i)
            else:
                self.add_message("line-too-long", line=i, args=(len(line), max_chars))

    @staticmethod
    def _first_comment_offset(
        tokens: TokenWrapper, line_start: int, lines: str, lineno: int
    ) -> int | None:
        """Offset in ``lines`` of the first comment token they contain, if any."""
        last_lineno = lineno + lines.count("\n")
        for idx in range(line_start, len(tokens)):
            row = tokens.start_line(idx)
            if row > last_lineno:
                break
            if tokens.type(idx) != tokenize.COMMENT or row < lineno:
                continue
            offset = 0
            for _ in range(row - lineno):
                offset = lines.index("\n", offset) + 1
            return offset + tokens.start_col(idx)
        return None

    @staticmethod
    def remove_pylint_option_from_lines(options_pattern_obj: Match[str]) -> str:
        """Remove the `# pylint ...` pattern from lines."""
        lines = options_pattern_obj.string
        return (
            lines[: options_pattern_obj.start(1)].rstrip()
            + lines[options_pattern_obj.end(1) :]
        )

    @staticmethod
    def is_line_length_check_activated(pylint_pattern_match_object: Match[str]) -> bool:
        """Return True if the line length check is activated."""
        try:
            for pragma in parse_pragma(pylint_pattern_match_object.group(2)):
                if pragma.action == "disable" and "line-too-long" in pragma.messages:
                    return False
        except PragmaParserError:
            # Printing useful information dealing with this error is done in the lint package
            pass
        return True

    @staticmethod
    def specific_splitlines(lines: str) -> list[str]:
        """Split lines according to universal newlines except those in a specific
        sets.
        """
        unsplit_ends = {
            "\x0b",  # synonym of \v
            "\x0c",  # synonym of \f
            "\x1c",
            "\x1d",
            "\x1e",
            "\x85",
            "\u2028",
            "\u2029",
        }
        res: list[str] = []
        buffer = ""
        for atomic_line in lines.splitlines(True):
            if atomic_line[-1] not in unsplit_ends:
                res.append(buffer + atomic_line)
                buffer = ""
            else:
                buffer += atomic_line
        return res

    def check_lines(
        self, tokens: TokenWrapper, line_start: int, lines: str, lineno: int
    ) -> None:
        """Check given lines for potential messages.

        Check if lines have:
        - a final newline
        - no trailing white-space
        - less than a maximum number of characters
        """
        # we're first going to do a rough check whether any lines in this set
        # go over the line limit. If none of them do, then we don't need to
        # parse out the pylint options later on and can just assume that these
        # lines are clean

        # we'll also handle the line ending check here to avoid double-iteration
        # unless the line lengths are suspect

        max_chars = self.linter.config.max_line_length

        split_lines = self.specific_splitlines(lines)

        for offset, line in enumerate(split_lines):
            if not line.endswith("\n"):
                self.add_message("missing-final-newline", line=lineno + offset)
                continue
            # We don't test for trailing whitespaces in strings
            # See https://github.com/pylint-dev/pylint/issues/6936
            # and https://github.com/pylint-dev/pylint/issues/3822
            if tokens.type(line_start) != tokenize.STRING:
                self.check_trailing_whitespace_ending(line, lineno + offset)

        # This check is purposefully simple and doesn't rstrip since this is running
        # on every line you're checking it's advantageous to avoid doing a lot of work
        potential_line_length_warning = any(
            len(line) > max_chars for line in split_lines
        )

        # if there were no lines passing the max_chars config, we don't bother
        # running the full line check (as we've met an even more strict condition)
        if not potential_line_length_warning:
            return

        # Line length check may be deactivated through `pylint: disable` comment
        # When the lines hold a comment, the pragma is in it: start the search
        # there, so a ``#`` inside a string before it is not taken for the pragma
        # (#11440). Without one, a pragma written inside a docstring still counts.
        comment_offset = self._first_comment_offset(tokens, line_start, lines, lineno)
        mobj = OPTION_PO.search(lines, comment_offset or 0)
        checker_off = False
        if mobj:
            if not self.is_line_length_check_activated(mobj):
                checker_off = True
            # The 'pylint: disable whatever' should not be taken into account for line length count
            lines = self.remove_pylint_option_from_lines(mobj)

        # Trailing pragmas from other tooling (``type: ignore`` for mypy, ``noqa``
        # for flake8, ``pragma: no cover`` for coverage, ...) should not be taken
        # into account for the line length count either.
        lines = _IGNORED_PRAGMA_RGX.sub("", lines)

        ignore_pattern_in_long_lines = self.linter.config.ignore_pattern_in_long_lines
        if ignore_pattern_in_long_lines:
            lines = ignore_pattern_in_long_lines.sub("", lines)

        # here we re-run specific_splitlines since we have filtered out pylint options above
        for offset, line in enumerate(self.specific_splitlines(lines)):
            self.check_line_length(line, lineno + offset, checker_off)

    def check_indent_level(self, string: str, expected: int, line_num: int) -> None:
        """Return the indent level of the string."""
        indent = self.linter.config.indent_string
        if indent == "\\t":  # \t is not interpreted in the configuration file
            indent = "\t"
        level = 0
        unit_size = len(indent)
        while string[:unit_size] == indent:
            string = string[unit_size:]
            level += 1
        suppl = ""
        while string and string[0] in " \t":
            suppl += string[0]
            string = string[1:]
        if level != expected or suppl:
            i_type = "spaces"
            if indent[0] == "\t":
                i_type = "tabs"
            self.add_message(
                "bad-indentation",
                line=line_num,
                args=(level * unit_size + len(suppl), i_type, expected * unit_size),
            )


def register(linter: PyLinter) -> None:
    linter.register_checker(FormatChecker(linter))
