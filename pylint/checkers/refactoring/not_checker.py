# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

import astroid
from astroid import nodes, objects

from pylint import checkers
from pylint.checkers import utils


class NotChecker(checkers.BaseChecker):
    """Checks for too many not in comparison expressions.

    - "not not" should trigger a warning
    - "not" followed by a comparison should trigger a warning
    """

    msgs = {
        "C0117": (
            'Consider changing "%s" to "%s"',
            "unnecessary-negation",
            "Used when a boolean expression contains an unneeded negation, "
            "e.g. when two negation operators cancel each other out.",
            {"old_names": [("C0113", "unneeded-not")]},
        )
    }
    name = "refactoring"
    reverse_op = {
        "<": ">=",
        "<=": ">",
        "==": "!=",
        "in": "not in",
        "is": "is not",
    }
    # Build the reverse direction by flipping the table instead of listing
    # every operator pair twice.
    reverse_op |= {value: key for key, value in reverse_op.items()}
    # sets and set-like dict views (dict.keys()/dict.items()) are not totally ordered,
    # so for example "not set(LEFT_VALS) <= set(RIGHT_VALS)" is not equivalent to
    # "set(LEFT_VALS) > set(RIGHT_VALS)", and likewise for "{}.items() <= {}.items()".
    skipped_nodes = (nodes.Set, objects.DictItems, objects.DictKeys)
    # 'builtins' py3, '__builtin__' py2
    skipped_classnames = [f"builtins.{qname}" for qname in ("set", "frozenset")]

    @utils.only_required_for_messages("unnecessary-negation")
    def visit_unaryop(self, node: nodes.UnaryOp) -> None:
        if node.op != "not":
            return
        operand = node.operand

        if isinstance(operand, nodes.UnaryOp) and operand.op == "not":
            self.add_message(
                "unnecessary-negation",
                node=node,
                args=(node.as_string(), operand.operand.as_string()),
            )
        elif isinstance(operand, nodes.Compare):
            left = operand.left
            # ignore multiple comparisons
            if len(operand.ops) > 1:
                return
            operator, right = operand.ops[0]
            if operator not in self.reverse_op:
                return
            # Ignore __ne__ as function of __eq__
            frame = node.frame()
            if frame.name == "__ne__" and operator == "==":
                return
            for _type in (utils.node_type(left), utils.node_type(right)):
                if not _type:
                    return
                # An inferred float can be NaN. Both x < y and x >= y
                # are then false, so negating one cannot give the other.
                if (
                    operator in {"<", "<=", ">", ">="}
                    and isinstance(_type, astroid.Instance)
                    and not isinstance(_type, nodes.Const)
                    and _type.is_subtype_of("builtins.float")
                ):
                    return
                if isinstance(_type, self.skipped_nodes):
                    return
                if isinstance(_type, astroid.Instance) and any(
                    _type.is_subtype_of(qname) for qname in self.skipped_classnames
                ):
                    return
            suggestion = (
                f"{left.as_string()} {self.reverse_op[operator]} {right.as_string()}"
            )
            self.add_message(
                "unnecessary-negation", node=node, args=(node.as_string(), suggestion)
            )
