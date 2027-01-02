# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Module to add McCabe checker class for pylint."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from astroid import nodes

from pylint import checkers
from pylint.checkers.utils import only_required_for_messages
from pylint.interfaces import HIGH

if TYPE_CHECKING:
    from pylint.lint import PyLinter

# Exact types, so that a simple statement is discarded with a single lookup.
# Pyright can't narrow a type with them, 'isinstance' could but it's slower.
_BRANCHES = frozenset({nodes.If, nodes.For, nodes.AsyncFor, nodes.While})
_TRIES = frozenset({nodes.Try, nodes.TryStar})
_FUNCTIONS = frozenset({nodes.FunctionDef, nodes.AsyncFunctionDef})
_TRANSPARENT = frozenset({nodes.ClassDef, nodes.With, nodes.AsyncWith})
_COMPOUND = _BRANCHES | _TRIES | _FUNCTIONS | _TRANSPARENT | {nodes.Match}


def _is_irrefutable(pattern: nodes.Pattern) -> bool:
    """Whether the pattern always matches: a wildcard, a capture name, or an
    as-pattern or or-pattern ending with one.
    """
    if isinstance(pattern, nodes.MatchAs):
        return pattern.pattern is None or _is_irrefutable(pattern.pattern)
    if isinstance(pattern, nodes.MatchOr):
        return _is_irrefutable(pattern.patterns[-1])
    return False


def _decision_points(body: list[nodes.NodeNG]) -> int:
    """Count the decision points of some statements, nested ones included.

    The McCabe rating of a piece of code is this count plus one. Expressions
    are never visited, only statements can hold a decision point.
    """
    count = 0
    for node in body:
        node_type = type(node)
        if node_type not in _COMPOUND:
            continue
        if node_type in _BRANCHES:
            # 'if', 'for' and 'while' all have an 'orelse', empty without 'else'.
            count += 1 + _decision_points(
                node.orelse  # pyright: ignore[reportAttributeAccessIssue]
            )
        elif node_type in _TRIES:
            # Only 'try' and 'try' with 'except*' have handlers.
            handlers = node.handlers  # pyright: ignore[reportAttributeAccessIssue]
            # The body of a 'finally' is not rated.
            count += 1 + len(handlers)
            # Both also have an 'orelse', empty without 'else'.
            count += _decision_points(
                node.orelse  # pyright: ignore[reportAttributeAccessIssue]
            )
            for handler in handlers:
                count += _decision_points(handler.body)
        elif node_type is nodes.Match:
            # The type is exactly 'Match', the only node with cases.
            cases = node.cases  # pyright: ignore[reportAttributeAccessIssue]
            # An irrefutable last case is the 'else' of the match.
            last_case = cases[-1]
            count += len(cases) - (
                last_case.guard is None and _is_irrefutable(last_case.pattern)
            )
            for case in cases:
                count += _decision_points(case.body)
            continue
        elif node_type in _FUNCTIONS:
            # A nested function is either called or not.
            count += 1
        # Every compound statement has a body, except 'match' handled above.
        count += _decision_points(
            node.body  # pyright: ignore[reportAttributeAccessIssue]
        )
    return count


def _ratings(body: list[nodes.NodeNG]) -> Iterator[tuple[nodes.NodeNG, int]]:
    """Yield the McCabe rating of each function and of each compound statement
    that is not in a function.
    """
    for node in body:
        node_type = type(node)
        if node_type in _FUNCTIONS:
            # A function, async or not, always has a body.
            yield node, 1 + _decision_points(
                node.body  # pyright: ignore[reportAttributeAccessIssue]
            )
        elif node_type in _TRANSPARENT:
            # 'class' and 'with' always have a body.
            yield from _ratings(
                node.body  # pyright: ignore[reportAttributeAccessIssue]
            )
        elif node_type in _COMPOUND:
            yield node, 1 + _decision_points([node])


class McCabeMethodChecker(checkers.BaseChecker):
    """Checks McCabe complexity cyclomatic threshold in methods and functions
    to validate a too complex code.
    """

    name = "design"

    msgs = {
        "R1260": (
            "%s is too complex. The McCabe rating is %d",
            "too-complex",
            "Used when a method or function is too complex based on "
            "McCabe Complexity Cyclomatic",
        )
    }
    options = (
        (
            "max-complexity",
            {
                "default": 10,
                "type": "int",
                "metavar": "<int>",
                "help": "McCabe complexity cyclomatic threshold",
            },
        ),
    )

    @only_required_for_messages("too-complex")
    def visit_module(self, node: nodes.Module) -> None:
        """Visit an nodes.Module node to check too complex rating and
        add message if is greater than max_complexity stored from options.
        """
        max_complexity = self.linter.config.max_complexity
        for checked_node, complexity in _ratings(node.body):
            if complexity <= max_complexity:
                continue
            if isinstance(checked_node, nodes.FunctionDef):
                node_name = f"'{checked_node.name}'"
            else:
                node_name = f"This '{checked_node.__class__.__name__.lower()}'"
            self.add_message(
                "too-complex",
                node=checked_node,
                confidence=HIGH,
                args=(node_name, complexity),
            )


def register(linter: PyLinter) -> None:
    linter.register_checker(McCabeMethodChecker(linter))
