# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Deciding whether the settings of a configuration file may be honoured.

Several options make pylint run code that the configuration file chooses, and
pylint finds configuration files on its own. ``--trust-config=never`` makes
pylint use the default value of every such option instead of what the file says,
and the default, ``ask``, puts the question to whoever is running pylint the
first time such a configuration file turns up. The answer is remembered.

The mode is read from the command line and the environment only. Reading it from
a configuration file would let the file under judgement declare itself
trustworthy, which is no decision at all.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import sys
from collections.abc import Callable, Collection
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, NamedTuple

import platformdirs

from pylint.__pkginfo__ import __version__
from pylint.config.argument import YES_VALUES
from pylint.utils import utils

TRUST_CONFIG_OPTION = "trust-config"
TRUST_CONFIG_ENV_VARIABLE = "PYLINT_TRUST_CONFIG"


class TrustMode(StrEnum):
    """What to do with the settings of a configuration file that run code."""

    ASK = "ask"
    """Ask, once per configuration file, and remember the answer.

    Only when pylint found the file on its own and someone is there to answer.
    """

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
    return TrustMode.ASK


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
    because: str = f"--{TRUST_CONFIG_OPTION}={TrustMode.NEVER.value}",
) -> tuple[dict[str, str], list[str]]:
    """Drop ``findings`` and say so, one line per setting."""
    for option in findings:
        print(
            f"pylint: ignoring '{option}' from '{config_file}' because "
            f"{EXECUTABLE_OPTIONS[option].reason} ({because}).",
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


TRUST_STORE_VERSION = 1


def store_path() -> Path:
    """Where the answers to the question are remembered.

    Deliberately not ``PYLINT_HOME``: that is a cache, which may be wiped at any
    time or restored from a CI artifact, and it can be pointed anywhere through
    the ``PYLINTHOME`` environment variable, which a project can set from its
    own ``tox.ini`` or ``Makefile``. A decision about trust must not live
    somewhere the project under analysis can reach.
    """
    return Path(platformdirs.user_config_dir("pylint")) / "trust.json"


def fingerprint(findings: dict[str, str]) -> str:
    """Identify the settings that were decided on, and nothing else.

    Only the settings that run code are part of it, so editing an unrelated part
    of ``pyproject.toml`` does not ask the question again, while changing one of
    them does.
    """
    payload = json.dumps(sorted(findings.items()), separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _is_owned_by_current_user(path: Path) -> bool:
    """Whether ``path`` belongs to the user running pylint.

    Always true where there is no ``getuid``, e.g. Windows, which relies on the
    permissions of the directory instead.
    """
    if not hasattr(os, "getuid"):  # pragma: no cover
        return True
    try:
        return path.stat().st_uid == os.getuid()
    except OSError:  # pragma: no cover
        return False


def load_store() -> dict[str, Any]:
    """Return the remembered decisions, or nothing at all.

    A store that cannot be read is a store with no answers in it. It must never
    be a reason for an analysis to fail.
    """
    path = store_path()
    if not path.is_file():
        return {}
    if not _is_owned_by_current_user(path):
        print(
            f"pylint: ignoring '{path}' because it is not owned by the current "
            "user; no configuration will be remembered as trusted.",
            file=sys.stderr,
        )
        return {}
    try:
        with open(path, encoding="utf-8") as stream:
            store = json.load(stream)
    except (OSError, ValueError):
        return {}
    if not isinstance(store, dict) or store.get("version") != TRUST_STORE_VERSION:
        return {}
    configs = store.get("configs")
    return configs if isinstance(configs, dict) else {}


def remember(config_file: Path, findings: dict[str, str], trusted: bool) -> None:
    """Write down the answer for ``config_file``."""
    configs = load_store()
    configs[str(config_file)] = {
        "decision": "trusted" if trusted else "untrusted",
        "fingerprint": fingerprint(findings),
        "settings": sorted(findings),
        # Always 'file' for now. It leaves room for an answer about a whole
        # directory without having to change the format.
        "scope": "file",
        "decided_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pylint_version": __version__,
    }
    path = store_path()
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Written with the final permissions from the start, and moved into
        # place in one step, so a second pylint reading it never sees a half
        # written file and never loses this answer.
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"version": TRUST_STORE_VERSION, "configs": configs}, stream)
        temporary.replace(path)
    except OSError as ex:
        print(
            f"pylint: unable to remember the answer in '{path}': {ex}", file=sys.stderr
        )
        try:
            temporary.unlink(missing_ok=True)
        except OSError:  # pragma: no cover
            pass


def _remembered_decision(config_file: Path, findings: dict[str, str]) -> bool | None:
    """Return the remembered answer, if it was about these very settings."""
    entry = load_store().get(str(config_file))
    if not isinstance(entry, dict):
        return None
    if entry.get("fingerprint") != fingerprint(findings):
        return None
    return bool(entry.get("decision") == "trusted")


def _can_ask(args_list: Collection[str]) -> bool:
    """Whether there is someone to answer the question.

    With '--from-stdin' the standard input is the code being analysed, not a
    person, which is how most editors call pylint.
    """
    if any(argument.startswith("--from-stdin") for argument in args_list):
        return False
    try:
        return sys.stdin.isatty() and sys.stderr.isatty()
    except (AttributeError, ValueError):  # pragma: no cover
        return False


def _readable(value: str) -> str:
    """Show a value without letting it take over the terminal."""
    shown = value.encode("unicode_escape").decode("ascii")
    return shown if len(shown) <= 120 else f"{shown[:117]}..."


def _ask(
    config_file: Path, findings: dict[str, str], changed: bool
) -> tuple[bool, bool]:
    """Put the question.

    Return whether it is trusted, and whether to remember.
    """
    since = " It has changed since you answered for it." if changed else ""
    lines = [
        "",
        "pylint: this configuration can run code.",
        "",
        f"  Configuration file : {config_file}{since}",
        "  Settings that run code:",
    ]
    lines += [
        f"    {option} = {_readable(value)}" f"  -> {EXECUTABLE_OPTIONS[option].reason}"
        for option, value in findings.items()
    ]
    lines += [
        "",
        'If you do not trust the authors of this project, answer "n". Pylint',
        "will still run; these settings will keep their default value.",
        f"Your answer is remembered in {store_path()}.",
        "",
    ]
    print("\n".join(lines), file=sys.stderr)

    for _ in range(3):
        # The question goes to stderr like the rest, and 'input' is called with
        # no argument of its own, so that stdout stays exactly the analysis.
        print(
            "Trust this configuration? Answer yes, once, or no (the default): ",
            end="",
            file=sys.stderr,
        )
        try:
            answer = input()  # pylint: disable=bad-builtin
        except (EOFError, KeyboardInterrupt, OSError):  # pragma: no cover
            print(file=sys.stderr)
            return False, False
        answer = answer.strip().lower()
        if answer in {"y", "yes"}:
            return True, True
        if answer in {"o", "once"}:
            return True, False
        if answer in {"", "n", "no"}:
            return False, True
        print(f"pylint: '{answer}' is not an answer.", file=sys.stderr)
    return False, False


def decide(
    config_data: dict[str, str],
    config_args: list[str],
    config_file: Path | None,
    *,
    is_explicit: bool,
    args_list: Collection[str],
    command_line_mode: str | None,
) -> tuple[dict[str, str], list[str]]:
    """Return the configuration content pylint is allowed to act on.

    Called once, right after the configuration file is parsed and before
    anything reads it, so every setting that runs code goes through here.
    """
    config_data, config_args = refuse_trust_config_from_a_file(
        config_data, config_args, config_file
    )

    mode = resolve_mode(command_line_mode)
    if mode is TrustMode.ALWAYS:
        return config_data, config_args

    findings = find_executable_settings(config_data)
    if not findings:
        # Nothing to decide, and no reason to go and read the store.
        return config_data, config_args

    if mode is TrustMode.NEVER:
        return refuse_executable_settings(
            config_data, config_args, findings, config_file
        )

    # From here on the mode is 'ask'.
    if config_file is None or is_explicit:
        # Naming a configuration file is already an answer to the question.
        return config_data, config_args

    remembered = _remembered_decision(config_file, findings)
    if remembered is None and _can_ask(args_list):
        trusted, worth_remembering = _ask(
            config_file, findings, changed=str(config_file) in load_store()
        )
        if worth_remembering:
            remember(config_file, findings, trusted)
    elif remembered is None:
        # Nobody to answer: behave the way pylint always has. Stopping here
        # would break every pipeline that uses 'init-hook' to set 'sys.path'.
        return config_data, config_args
    else:
        trusted = remembered

    if trusted:
        return config_data, config_args
    return refuse_executable_settings(
        config_data, config_args, findings, config_file, "you answered no"
    )
