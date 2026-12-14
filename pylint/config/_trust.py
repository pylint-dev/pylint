# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Deciding whether the settings of a configuration file may be honoured.

Several options make pylint run code that the configuration file chooses, and
pylint finds configuration files on its own. ``--trust-config=never`` makes
pylint use the default value of every such option instead of what the file says.

The mode is read from the command line and the environment only. Reading it from
a configuration file would let the file under judgement declare itself
trustworthy, which is no decision at all.
"""

from __future__ import annotations

import ast
import os
import sys
from collections.abc import Callable, Collection
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

from pylint.config.argument import YES_VALUES
from pylint.utils import utils

TRUST_CONFIG_OPTION = "trust-config"
TRUST_CONFIG_ENV_VARIABLE = "PYLINT_TRUST_CONFIG"


class TrustMode(StrEnum):
    """What to do with the settings of a configuration file that run code."""

    ALWAYS = "always"
    """Honour them.

    This is what pylint has always done.
    """

    NEVER = "never"
    """Use the default value of each of them instead."""


def _runs_a_hook(value: str) -> bool:
    return bool(utils._unquote(value).strip())


def _is_not_empty(value: str) -> bool:
    return bool(utils._splitstrip(value))


def _is_yes(value: str) -> bool:
    return value.strip().lower() in YES_VALUES


def _loads_a_reporter(value: str) -> bool:
    """Whether an ``output-format`` value imports a class or writes to a file."""
    for reporter in utils._splitstrip(value):
        name, _, output_file = reporter.partition(":")
        if "." in name or output_file:
            return True
    return False


_SCORE_FUNCTIONS = frozenset(("abs", "float", "int", "max", "min", "round"))
_SCORE_VARIABLES = frozenset(
    ("fatal", "error", "warning", "refactor", "convention", "info", "statement")
)
# What a score needs: numbers, the message counters, arithmetic, comparisons
# and a conditional. Attribute access, subscripts, lambdas and comprehensions
# are all absent, and they are how an expression passed to eval() reaches the
# rest of Python.
_SCORE_NODES = (
    ast.Expression,
    ast.Constant,
    ast.Name,
    ast.Load,
    ast.Call,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.operator,
    ast.unaryop,
    ast.boolop,
    ast.cmpop,
)


def _is_more_than_a_score(value: str) -> bool:
    """Whether an ``evaluation`` expression can do more than compute a score.

    The default expression, its older form that many projects still carry, and
    the variations people write only combine the message counters with
    arithmetic, so they are not worth a question.
    """
    try:
        tree = ast.parse(value, mode="eval")
    except (SyntaxError, ValueError):
        # eval() refuses it in the same way, so nothing runs.
        return False
    for node in ast.walk(tree):
        if not isinstance(node, _SCORE_NODES):
            return True
        if isinstance(node, ast.Constant) and not isinstance(node.value, (int, float)):
            return True
        if isinstance(node, ast.Name) and node.id not in (
            _SCORE_VARIABLES | _SCORE_FUNCTIONS
        ):
            return True
        if isinstance(node, ast.Call) and not (
            isinstance(node.func, ast.Name) and node.func.id in _SCORE_FUNCTIONS
        ):
            return True
    return False


class _ExecutableOption(NamedTuple):
    """An option that makes pylint run code, and what makes a value do so."""

    reason: str
    """Why the option runs code, as said in the message about ignoring it."""

    runs_code: Callable[[str], bool]
    """Whether a given value of the option actually does."""


_IMPORTS_C_EXTENSIONS = "these C extensions are imported into the running interpreter"

# Options that make pylint run code, or write where the configuration file says.
EXECUTABLE_OPTIONS: dict[str, _ExecutableOption] = {
    "init-hook": _ExecutableOption("it is run with exec()", _runs_a_hook),
    "load-plugins": _ExecutableOption(
        "the plugins are imported and run", _is_not_empty
    ),
    "output-format": _ExecutableOption(
        "it imports a reporter, or writes to a file", _loads_a_reporter
    ),
    "unsafe-load-any-extension": _ExecutableOption(
        "C extensions are imported into the running interpreter", _is_yes
    ),
    "extension-pkg-allow-list": _ExecutableOption(_IMPORTS_C_EXTENSIONS, _is_not_empty),
    "extension-pkg-whitelist": _ExecutableOption(_IMPORTS_C_EXTENSIONS, _is_not_empty),
    "source-roots": _ExecutableOption(
        "these directories are added to sys.path", _is_not_empty
    ),
    "evaluation": _ExecutableOption(
        "it is run with eval() and does more than compute a score",
        _is_more_than_a_score,
    ),
    "spelling-store-unknown-words": _ExecutableOption(
        "words are appended to the file named by 'spelling-private-dict-file'",
        _is_yes,
    ),
}


def resolve_mode(command_line_mode: str | None) -> TrustMode:
    """Return the mode to use, from the command line or the environment.

    A value that is not a mode is reported and ignored, rather than stopping a
    run over a typo in an environment variable.
    """
    for value, origin in (
        (command_line_mode, f"--{TRUST_CONFIG_OPTION}"),
        (os.environ.get(TRUST_CONFIG_ENV_VARIABLE), TRUST_CONFIG_ENV_VARIABLE),
    ):
        if value is None:
            continue
        try:
            return TrustMode(value.strip().lower())
        except ValueError:
            modes = ", ".join(mode.value for mode in TrustMode)
            print(
                f"pylint: ignoring {origin}={value!r}, it should be one of {modes}.",
                file=sys.stderr,
            )
    return TrustMode.ALWAYS


def mode_from_arguments(args: list[str]) -> str | None:
    """Find ``--trust-config`` in raw command line arguments.

    The mode has to be known before the arguments are pre-processed, because
    ``--init-hook`` is run during pre-processing and may come first.
    """
    option = f"--{TRUST_CONFIG_OPTION}"
    for index, argument in enumerate(args):
        if argument == option:
            return args[index + 1] if index + 1 < len(args) else None
        if argument.startswith(f"{option}="):
            return argument.partition("=")[2]
    return None


def find_executable_settings(config_data: dict[str, str]) -> dict[str, str]:
    """Return the settings of ``config_data`` that make pylint run code."""
    return {
        option: config_data[option]
        for option, executable in EXECUTABLE_OPTIONS.items()
        if option in config_data and executable.runs_code(config_data[option])
    }


def drop_options(
    config_data: dict[str, str], config_args: list[str], options: Collection[str]
) -> tuple[dict[str, str], list[str]]:
    """Return the configuration content without ``options``.

    Both the parsed content and the arguments built from it are returned without
    them, so neither the code reading ``config_data`` directly nor argparse ever
    sees them, and each option keeps its default value.
    """
    remaining_data = {
        option: value for option, value in config_data.items() if option not in options
    }

    # A configuration file always contributes '--option' then its value, as two
    # separate arguments; see '_RawConfParser'. Walking them in pairs is what
    # keeps a value that looks like an option from being taken for one.
    remaining_args: list[str] = []
    for index in range(0, len(config_args), 2):
        if config_args[index].removeprefix("--") not in options:
            remaining_args.extend(config_args[index : index + 2])
    return remaining_data, remaining_args


def refuse_executable_settings(
    config_data: dict[str, str],
    config_args: list[str],
    findings: dict[str, str],
    config_file: Path | None,
) -> tuple[dict[str, str], list[str]]:
    """Drop ``findings`` and say so, one line per setting."""
    for option in findings:
        print(
            f"pylint: ignoring '{option}' from '{config_file}' because "
            f"{EXECUTABLE_OPTIONS[option].reason} "
            f"(--{TRUST_CONFIG_OPTION}={TrustMode.NEVER.value}).",
            file=sys.stderr,
        )
    return drop_options(config_data, config_args, findings)


def refuse_trust_config_from_a_file(
    config_data: dict[str, str], config_args: list[str], config_file: Path | None
) -> tuple[dict[str, str], list[str]]:
    """Drop ``trust-config`` when a configuration file sets it.

    The option is registered so that it shows in ``--help``, but a file cannot
    be the one to say whether it is trusted. Saying so is better than ignoring
    it quietly.
    """
    if TRUST_CONFIG_OPTION not in config_data:
        return config_data, config_args
    print(
        f"pylint: '{TRUST_CONFIG_OPTION}' cannot be set from a configuration file "
        f"(found in '{config_file}'); ignoring it.",
        file=sys.stderr,
    )
    return drop_options(config_data, config_args, {TRUST_CONFIG_OPTION})
