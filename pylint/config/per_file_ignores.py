# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""The ``per-file-ignores`` option, which follows ruff's ``lint.per-file-ignores``.

Each entry maps a glob pattern to a message to ignore in the files that match it.
Patterns use the syntax of the ``globset`` Rust crate, as ruff does:

* ``*`` and ``?`` also match ``/``, so ``tests/*`` matches ``tests/unit/test_a.py``
* ``**`` as a whole path segment matches zero or more directories
* ``[abc]``, ``[a-z]``, ``[!abc]`` and ``[^abc]`` are character classes
* ``{a,b}`` matches either alternative
* a backslash escapes the next character, except on Windows where it is a separator
* matching is case-sensitive

A pattern matches a file if it matches the file's base name, or if it matches the file's
absolute path once the pattern is joined to its root: the directory of the
configuration file it comes from, or the current directory for the command line.
A pattern starting with ``!`` is negated: it applies to the files it does not match.
"""

from __future__ import annotations

import argparse
import os
import posixpath
import re
from pathlib import Path, PurePath
from re import Pattern
from typing import NamedTuple

from pylint import utils as pylint_utils


class PerFileIgnore(NamedTuple):
    """One ``<pattern>:<message>`` entry of the ``per-file-ignores`` option."""

    pattern: str
    """The pattern as written, including a leading ``!`` if it is negated."""

    message: str
    """A message id or symbol, a checker name, a category, or ``all``."""

    root: str | None = None
    """The directory relative patterns are anchored to, ``None`` for the current
    directory.
    """

    def __str__(self) -> str:
        return f"{self.pattern}:{self.message}"


class _GlobError(ValueError):
    """The glob pattern is invalid."""


def _translate_stars(glob: str, index: int, tokens: list[str]) -> int:
    """Translate the stars starting at ``glob[index]`` and return the next index.

    ``**`` is recursive when it is a whole path segment, otherwise it is a ``*``.
    """
    end = index
    while end < len(glob) and glob[end] == "*":
        end += 1
    segment_start = index == 0 or glob[index - 1] == "/"
    segment_end = end == len(glob) or glob[end] == "/"
    after_slash = bool(tokens) and tokens[-1] == "/"
    if end - index != 2 or not segment_start or not segment_end:
        tokens.append(".*")
    elif end == len(glob):
        if after_slash:
            # 'a/**' matches everything under 'a/'
            tokens[-1] = "/.*"
        else:
            # '**' alone matches everything
            tokens.append(".*")
    elif after_slash:
        # 'a/**/b' matches 'a/b', 'a/x/b', 'a/x/y/b'
        tokens[-1] = "(?:/|/.*/)"
        end += 1
    else:
        # '**/b' matches 'b', 'x/b', '/x/y/b'
        tokens.append("(?:/?|.*/)")
        end += 1
    return end


def _translate_sequence(glob: str, index: int, in_braces: bool) -> tuple[str, int]:
    """Translate glob tokens to a regular expression until the end of the pattern, or
    until a ``,`` or ``}`` that ends an alternative.
    """
    tokens: list[str] = []
    length = len(glob)
    while index < length:
        char = glob[index]
        if in_braces and char in ",}":
            return "".join(tokens), index
        if char == "*":
            index = _translate_stars(glob, index, tokens)
        elif char == "?":
            tokens.append(".")
            index += 1
        elif char == "[":
            token, index = _translate_class(glob, index)
            tokens.append(token)
        elif char == "{":
            alternatives: list[str] = []
            while True:
                alternative, index = _translate_sequence(glob, index + 1, True)
                alternatives.append(alternative)
                if index == length:
                    raise _GlobError("unclosed alternate group; missing '}'")
                if glob[index] == "}":
                    break
            tokens.append(f"(?:{'|'.join(alternatives)})")
            index += 1
        elif char == "}":
            raise _GlobError("unopened alternate group; missing '{'")
        elif char == "\\":
            if index + 1 == length:
                raise _GlobError("dangling '\\'")
            tokens.append(re.escape(glob[index + 1]))
            index += 2
        else:
            tokens.append(re.escape(char))
            index += 1
    return "".join(tokens), index


def _translate_class(glob: str, index: int) -> tuple[str, int]:
    """Translate the character class starting at ``glob[index] == '['``."""
    index += 1
    negated = index < len(glob) and glob[index] in "!^"
    if negated:
        index += 1
    start = index
    members: list[str] = []
    while index < len(glob) and (glob[index] != "]" or index == start):
        char = glob[index]
        is_range = (
            char == "-"
            and index != start
            and glob[index + 1 : index + 2] not in {"", "]"}
        )
        members.append("-" if is_range else re.escape(char))
        index += 1
    if index == len(glob):
        raise _GlobError("unclosed character class; missing ']'")
    return f"[{'^' if negated else ''}{''.join(members)}]", index + 1


def _glob_to_regex(glob: str) -> Pattern[str]:
    """Compile a glob pattern to a regular expression matching the whole string."""
    # On Windows, '\\' is a separator and cannot escape a character
    regex, _ = _translate_sequence(_to_posix(glob), 0, False)
    try:
        return re.compile(f"(?s:{regex})\\Z")
    except re.error as e:
        # A character class with a reversed range, like '[z-a]'
        raise _GlobError(str(e)) from e


def _split_negation(pattern: str) -> tuple[str, bool]:
    if pattern.startswith("!"):
        return pattern[1:], True
    return pattern, False


def _per_file_ignores_transformer(value: str) -> tuple[PerFileIgnore, ...]:
    """Transform a comma separated list of ``<pattern>:<message>`` entries."""
    entries: list[PerFileIgnore] = []
    for entry in pylint_utils._check_regexp_csv(value):
        pattern, _, message = entry.rpartition(":")
        pattern, message = pattern.strip(), message.strip()
        if not pattern or not message:
            raise argparse.ArgumentTypeError(
                f"Invalid value '{entry}': expected <pattern>:<message>"
            )
        try:
            _glob_to_regex(_split_negation(pattern)[0])
        except _GlobError as e:
            raise argparse.ArgumentTypeError(
                f"Invalid glob '{pattern}' in '{entry}': {e}"
            ) from None
        entries.append(PerFileIgnore(pattern, message))
    return tuple(entries)


def _anchor(
    entries: tuple[PerFileIgnore, ...], root: str | Path
) -> tuple[PerFileIgnore, ...]:
    """Anchor the entries read from a configuration file to its directory."""
    root = os.path.abspath(root)
    return tuple(e._replace(root=root) if e.root is None else e for e in entries)


def _to_posix(path: str) -> str:
    return path.replace(os.sep, "/")


class _CompiledPerFileIgnore(NamedTuple):
    basename: Pattern[str]
    absolute: Pattern[str]
    negated: bool
    msgids: frozenset[str]

    def applies_to(self, basename: str, absolute: str) -> bool:
        matches = bool(self.basename.match(basename) or self.absolute.match(absolute))
        return matches != self.negated


def _as_table(entries: tuple[PerFileIgnore, ...]) -> dict[str, list[str]]:
    """Group the entries by pattern, as in ruff's toml table."""
    table: dict[str, list[str]] = {}
    for entry in entries:
        table.setdefault(entry.pattern, []).append(entry.message)
    return table


def _compile(
    pattern: str, root: str | None, msgids: frozenset[str]
) -> _CompiledPerFileIgnore:
    glob, negated = _split_negation(pattern)
    if PurePath(glob).is_absolute():
        absolute = glob
    else:
        absolute = posixpath.join(_to_posix(root or os.getcwd()), _to_posix(glob))
    return _CompiledPerFileIgnore(
        basename=_glob_to_regex(glob),
        absolute=_glob_to_regex(posixpath.normpath(_to_posix(absolute))),
        negated=negated,
        msgids=msgids,
    )


class PerFileIgnores:
    """Find the messages to ignore in a file."""

    def __init__(self, entries: dict[tuple[str, str | None], frozenset[str]]) -> None:
        """:param entries: The message ids to ignore, by pattern and root."""
        self._compiled = [
            _compile(pattern, root, msgids)
            for (pattern, root), msgids in entries.items()
        ]
        self._cache: dict[str, frozenset[str]] = {}

    def ignored_msgids(self, filepath: str) -> frozenset[str]:
        try:
            return self._cache[filepath]
        except KeyError:
            pass
        absolute = posixpath.normpath(_to_posix(os.path.abspath(filepath)))
        basename = posixpath.basename(absolute)
        ignored = frozenset(
            msgid
            for compiled in self._compiled
            if compiled.applies_to(basename, absolute)
            for msgid in compiled.msgids
        )
        self._cache[filepath] = ignored
        return ignored
