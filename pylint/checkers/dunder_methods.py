# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Errors to fix: remove a line once the file is clean for it
# pyright: reportAttributeAccessIssue=false

from __future__ import annotations

from typing import TYPE_CHECKING

from astroid import Instance, nodes
from astroid.util import UninferableBase

from pylint.checkers import BaseChecker
from pylint.checkers.utils import safe_infer
from pylint.constants import DUNDER_METHODS, UNNECESSARY_DUNDER_CALL_LAMBDA_EXCEPTIONS
from pylint.interfaces import HIGH

if TYPE_CHECKING:
    from pylint.lint import PyLinter

# How many positional arguments the suggested replacement can pass to the
# dunder method. A call with more arguments (or any keyword argument) cannot
# be rewritten with that replacement, e.g. ``decimal.Decimal.__str__(eng=True)``
# or ``x.__add__(y, context)``. ``__init__`` and ``__call__`` are absent
# because instantiating or invoking the object accepts any arguments.
_DUNDER_MAX_ARGS: dict[str, int] = {
    **dict.fromkeys(
        (
            "__del__",
            "__repr__",
            "__str__",
            "__bytes__",
            "__hash__",
            "__bool__",
            "__dir__",
            "__len__",
            "__length_hint__",
            "__iter__",
            "__next__",
            "__reversed__",
            "__neg__",
            "__pos__",
            "__abs__",
            "__invert__",
            "__complex__",
            "__int__",
            "__float__",
            "__trunc__",
            "__floor__",
            "__ceil__",
            "__enter__",
            "__aenter__",
            "__copy__",
            "__fspath__",
            "__aiter__",
        ),
        0,
    ),
    **dict.fromkeys(
        (
            # format(), round() and copy.deepcopy() take one extra argument,
            # as does anext() for its default value.
            "__format__",
            "__round__",
            "__deepcopy__",
            "__anext__",
            "__lt__",
            "__le__",
            "__eq__",
            "__ne__",
            "__gt__",
            "__ge__",
            "__getattr__",
            "__getattribute__",
            "__delattr__",
            "__instancecheck__",
            "__subclasscheck__",
            "__getitem__",
            "__delitem__",
            "__contains__",
            "__add__",
            "__sub__",
            "__mul__",
            "__matmul__",
            "__truediv__",
            "__floordiv__",
            "__mod__",
            "__divmod__",
            "__lshift__",
            "__rshift__",
            "__and__",
            "__xor__",
            "__or__",
            "__radd__",
            "__rsub__",
            "__rmul__",
            "__rmatmul__",
            "__rtruediv__",
            "__rfloordiv__",
            "__rmod__",
            "__rdivmod__",
            "__rlshift__",
            "__rrshift__",
            "__rand__",
            "__rxor__",
            "__ror__",
            "__iadd__",
            "__isub__",
            "__imul__",
            "__imatmul__",
            "__itruediv__",
            "__ifloordiv__",
            "__imod__",
            "__ipow__",
            "__ilshift__",
            "__irshift__",
            "__iand__",
            "__ixor__",
            "__ior__",
        ),
        1,
    ),
    # setattr(), subscript assignment and pow() take two extra arguments.
    "__setattr__": 2,
    "__setitem__": 2,
    "__pow__": 2,
    "__rpow__": 2,
}


class DunderCallChecker(BaseChecker):
    """Check for unnecessary dunder method calls.

    Docs: https://docs.python.org/3/reference/datamodel.html#basic-customization
    We exclude names in list pylint.constants.EXTRA_DUNDER_METHODS such as
    __index__ (see https://github.com/pylint-dev/pylint/issues/6795)
    since these either have no alternative method of being called or
    have a genuine use case for being called manually.

    Additionally, we exclude classes that are not instantiated since these
    might be used to access the dunder methods of a base class of an instance.
    This includes type(obj) and obj.__class__ when they can't be inferred.
    We also exclude dunder method calls on super() since
    these can't be written in an alternative manner.
    """

    name = "unnecessary-dunder-call"
    msgs = {
        "C2801": (
            "Unnecessarily calls dunder method %s. %s.",
            "unnecessary-dunder-call",
            "Used when a dunder method is manually called instead "
            "of using the corresponding function/method/operator.",
        ),
    }
    options = ()

    def open(self) -> None:
        self._dunder_methods: dict[str, str] = {}
        for since_vers, dunder_methods in DUNDER_METHODS.items():
            if since_vers <= self.linter.config.py_version:
                self._dunder_methods.update(dunder_methods)

    @staticmethod
    def within_dunder_or_lambda_def(node: nodes.NodeNG) -> bool:
        """Check if dunder method call is within a dunder method definition."""
        parent = node.parent
        while parent is not None:
            if (
                isinstance(parent, nodes.FunctionDef)
                and parent.name.startswith("__")
                and parent.name.endswith("__")
            ) or DunderCallChecker.is_lambda_rule_exception(parent, node):
                return True
            parent = parent.parent
        return False

    @staticmethod
    def is_lambda_rule_exception(ancestor: nodes.NodeNG, node: nodes.NodeNG) -> bool:
        return (
            isinstance(ancestor, nodes.Lambda)
            and node.func.attrname in UNNECESSARY_DUNDER_CALL_LAMBDA_EXCEPTIONS
        )

    @staticmethod
    def is_class_of_object(node: nodes.NodeNG) -> bool:
        """Check if ``node`` is ``type(obj)`` or ``obj.__class__``."""
        match node:
            case nodes.Call(func=nodes.Name(name="type")):
                return True
            case nodes.Attribute(attrname="__class__"):
                return True
        return False

    def visit_call(self, node: nodes.Call) -> None:
        """Check if method being called is an unnecessary dunder method."""
        if (
            isinstance(node.func, nodes.Attribute)
            and node.func.attrname in self._dunder_methods
            and not self.within_dunder_or_lambda_def(node)
            and not (
                isinstance(node.func.expr, nodes.Call)
                and isinstance(node.func.expr.func, nodes.Name)
                and node.func.expr.func.name == "super"
            )
            and not self.is_class_of_object(node.func.expr)
        ):
            max_args = _DUNDER_MAX_ARGS.get(node.func.attrname)
            if max_args is not None and (node.keywords or len(node.args) > max_args):
                # The replacement cannot pass these arguments, so the
                # explicit dunder call is necessary.
                return
            inf_expr = safe_infer(node.func.expr)
            if not (
                inf_expr is None or isinstance(inf_expr, (Instance, UninferableBase))
            ):
                # Skip dunder calls to non instantiated classes.
                return

            self.add_message(
                "unnecessary-dunder-call",
                node=node,
                args=(node.func.attrname, self._dunder_methods[node.func.attrname]),
                confidence=HIGH,
            )


def register(linter: PyLinter) -> None:
    linter.register_checker(DunderCallChecker(linter))
