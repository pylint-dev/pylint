# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Errors to fix: remove a line once the file is clean for it
# pyright: reportArgumentType=false
# pyright: reportAttributeAccessIssue=false

"""Check for use of for loops that only check for a condition."""

from __future__ import annotations

from typing import TYPE_CHECKING

from astroid import nodes

from pylint.checkers import BaseChecker
from pylint.checkers.utils import (
    assigned_bool,
    only_required_for_messages,
    returns_bool,
    safe_infer,
)
from pylint.interfaces import HIGH

if TYPE_CHECKING:
    from pylint.lint.pylinter import PyLinter


class ConsiderUsingAnyOrAllChecker(BaseChecker):
    name = "consider-using-any-or-all"
    msgs = {
        "C0501": (
            "`for` loop could be `%s`",
            "consider-using-any-or-all",
            "A for loop that checks for a condition and return a bool can be replaced with any or all.",
        )
    }

    @only_required_for_messages("consider-using-any-or-all")
    def visit_for(self, node: nodes.For) -> None:
        if len(node.body) != 1:  # Only If node with no Else
            return
        if not isinstance(node.body[0], nodes.If):
            return
        if node.orelse or node.body[0].orelse:
            # The else clause of the loop or of the if would be lost
            return

        # Avoid suggesting a second quantifier around an existing any/all call.
        condition = node.body[0].test
        if isinstance(condition, nodes.UnaryOp) and condition.op == "not":
            condition = condition.operand
        if isinstance(condition, nodes.Call) and isinstance(condition.func, nodes.Name):
            if condition.func.name in {"any", "all"}:
                func = safe_infer(condition.func)
                if (
                    isinstance(func, nodes.FunctionDef)
                    and func.root().name == "builtins"
                ):
                    return

        if_children = list(node.body[0].get_children())
        node_after_loop = node.next_sibling()

        if self._assigned_reassigned_returned(node, node_after_loop):
            # The value returned if no item matches is the one assigned before the loop
            final_return_bool = node.previous_sibling().value.value
            suggested_string = self._build_suggested_string(node, final_return_bool)
            self.add_message(
                "consider-using-any-or-all",
                node=node,
                args=suggested_string,
                confidence=HIGH,
            )
            return

        if self._if_statement_returns_bool(if_children, node_after_loop):
            final_return_bool = node_after_loop.value.value
            suggested_string = self._build_suggested_string(node, final_return_bool)
            self.add_message(
                "consider-using-any-or-all",
                node=node,
                args=suggested_string,
                confidence=HIGH,
            )
            return

    @staticmethod
    def _if_statement_returns_bool(
        if_children: list[nodes.NodeNG], node_after_loop: nodes.NodeNG
    ) -> bool:
        """Detect for-loop, if-statement, return pattern:

        Ex:
            def any_uneven(items):
                for item in items:
                    if not item % 2 == 0:
                        return True
                return False
        """
        if len(if_children) != 2:
            # The If node has only a comparison and return
            return False
        if not returns_bool(if_children[1]):
            return False

        # Check for terminating boolean return right after the loop, it must
        # differ from the boolean returned inside the loop
        return (
            returns_bool(node_after_loop)
            and if_children[1].value.value is not node_after_loop.value.value
        )

    @staticmethod
    def _assigned_reassigned_returned(
        node: nodes.For, node_after_loop: nodes.NodeNG
    ) -> bool:
        """Detect boolean-assign, for-loop, re-assign, return pattern:

        Ex:
            def check_lines(lines, max_chars):
                long_line = False
                for line in lines:
                    if len(line) > max_chars:
                        long_line = True
                    # no elif / else statement
                return long_line
        """
        node_before_loop = node.previous_sibling()

        if not assigned_bool(node_before_loop):
            # node before loop isn't assigning to boolean
            return False

        # The if-node must only flip the boolean assigned before the loop,
        # optionally followed by a break. Anything else would be lost.
        if_body = node.body[0].body
        first_assign = if_body[0]
        if not (
            assigned_bool(first_assign)
            and first_assign.value.value is not node_before_loop.value.value
            and all(isinstance(child, nodes.Break) for child in if_body[1:])
        ):
            return False
        first_target = first_assign.targets[0]
        target_before_loop = node_before_loop.targets[0]

        if not (
            isinstance(first_target, nodes.AssignName)
            and isinstance(target_before_loop, nodes.AssignName)
        ):
            return False

        node_before_loop_name = node_before_loop.targets[0].name
        return (
            first_target.name == node_before_loop_name
            and isinstance(node_after_loop, nodes.Return)
            and isinstance(node_after_loop.value, nodes.Name)
            and node_after_loop.value.name == node_before_loop_name
        )

    @staticmethod
    def _build_suggested_string(node: nodes.For, final_return_bool: bool) -> str:
        """When a nodes.For node can be rewritten as an any/all statement, return a
        suggestion for that statement.

        'final_return_bool' is the boolean literal returned after the for loop if all
        conditions fail.
        """
        loop_var = node.target.as_string()
        loop_iter = node.iter.as_string()
        test_node = next(node.body[0].get_children())

        match test_node:
            case nodes.UnaryOp(op="not"):
                # The condition is negated. Advance the node to the operand and modify the suggestion
                test_node = test_node.operand
                suggested_function = "all" if final_return_bool else "not all"
            case _:
                suggested_function = "not any" if final_return_bool else "any"

        test = test_node.as_string()
        return f"{suggested_function}({test} for {loop_var} in {loop_iter})"


def register(linter: PyLinter) -> None:
    linter.register_checker(ConsiderUsingAnyOrAllChecker(linter))
