# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

from typing import TYPE_CHECKING

from astroid import nodes

from pylint.checkers import BaseChecker
from pylint.constants import (
    DUNDER_METHODS,
    DUNDER_METHODS_SINCE,
    DUNDER_PROPERTIES,
    EXTRA_DUNDER_METHODS,
)
from pylint.interfaces import HIGH

if TYPE_CHECKING:
    from pylint.lint import PyLinter

# Dunder methods that cannot be ``async def``: Python checks the type of their
# return value, uses it as a bool, or ignores it, so the coroutine an
# ``async def`` returns is never awaited. The value is the async method that
# was probably meant. ``__aiter__`` is handled apart: it can be an async
# generator.
ASYNC_INCOMPATIBLE_DUNDER_METHODS = {
    "__enter__": "__aenter__",
    "__exit__": "__aexit__",
    "__iter__": "__aiter__",
    "__next__": "__anext__",
    **dict.fromkeys(
        (
            # The return value must have a given type.
            "__init__",
            "__await__",
            "__bool__",
            "__len__",
            "__length_hint__",
            "__hash__",
            "__index__",
            "__int__",
            "__float__",
            "__complex__",
            "__str__",
            "__repr__",
            "__bytes__",
            "__format__",
            "__fspath__",
            "__sizeof__",
            "__dir__",
            "__reduce__",
            "__reduce_ex__",
            "__getnewargs__",
            "__getnewargs_ex__",
            "__getstate__",
            # The return value is used as a bool, so a coroutine is always true.
            "__contains__",
            "__eq__",
            "__ne__",
            "__lt__",
            "__le__",
            "__gt__",
            "__ge__",
            "__instancecheck__",
            "__subclasscheck__",
            "__subclasshook__",
            # The return value is ignored.
            "__del__",
            "__setitem__",
            "__delitem__",
            "__setattr__",
            "__delattr__",
            "__set__",
            "__delete__",
            "__set_name__",
            "__setstate__",
            "__init_subclass__",
            "__post_init__",
        ),
        "",
    ),
}


class DunderChecker(BaseChecker):
    """Checks related to dunder methods."""

    name = "dunder"
    msgs = {
        "W3201": (
            "Bad or misspelled dunder method name %s.",
            "bad-dunder-name",
            "Used when a dunder method is misspelled or defined with a name "
            "not within the predefined list of dunder names, or defined with "
            "``async def`` when Python cannot await the coroutine it returns.",
        ),
    }
    options = (
        (
            "good-dunder-names",
            {
                "default": [],
                "type": "csv",
                "metavar": "<comma-separated names>",
                "help": "Good dunder names which should always be accepted.",
            },
        ),
    )

    def open(self) -> None:
        self._dunder_methods = set(DUNDER_PROPERTIES)
        for extra_dunder_methods in EXTRA_DUNDER_METHODS.values():
            self._dunder_methods.update(extra_dunder_methods)
        for dunder_methods in DUNDER_METHODS.values():
            self._dunder_methods.update(dunder_methods)
        # Dunder methods that Python does not call yet at py-version.
        self._newer_dunder_methods = {
            name: since_vers
            for since_vers, dunder_names in DUNDER_METHODS_SINCE.items()
            if since_vers > self.linter.config.py_version
            for name in dunder_names
        }
        for dunder_names in DUNDER_METHODS_SINCE.values():
            self._dunder_methods.update(dunder_names)
        self._dunder_methods.difference_update(self._newer_dunder_methods)
        self._dunder_methods.update(self.linter.config.good_dunder_names)

    def visit_functiondef(self, node: nodes.FunctionDef) -> None:
        """Check if known dunder method is misspelled or dunder name is not one
        of the pre-defined names.
        """
        self._check_dunder_name(node)

    def visit_asyncfunctiondef(self, node: nodes.AsyncFunctionDef) -> None:
        """Also check that Python can await the coroutine an async dunder method
        returns.
        """
        if self._check_dunder_name(node):
            return
        if not node.is_method() or node.name in self.linter.config.good_dunder_names:
            return
        if node.name == "__aiter__":
            # An async generator is the async iterator ``__aiter__`` returns.
            if not node.is_generator():
                self._add_bad_dunder_name(
                    node, "__aiter__ (cannot be async unless it is an async generator)"
                )
            return
        if node.name in ASYNC_INCOMPATIBLE_DUNDER_METHODS:
            async_name = ASYNC_INCOMPATIBLE_DUNDER_METHODS[node.name]
            reason = (
                f"cannot be async, use {async_name}"
                if async_name
                else "cannot be async"
            )
            self._add_bad_dunder_name(node, f"{node.name} ({reason})")

    def _check_dunder_name(self, node: nodes.FunctionDef) -> bool:
        """Report a dunder name Python never calls, return True if reported."""
        # ignore module-level functions
        if (
            not node.is_method()
            or not node.name.startswith("_")
            or not node.name.endswith("_")
            or node.name in self._dunder_methods
        ):
            return False
        if node.name in self._newer_dunder_methods:
            major, minor = self._newer_dunder_methods[node.name]
            self._add_bad_dunder_name(
                node, f"{node.name} (not called before Python {major}.{minor})"
            )
        else:
            self._add_bad_dunder_name(node, node.name)
        return True

    def _add_bad_dunder_name(self, node: nodes.FunctionDef, name: str) -> None:
        self.add_message("bad-dunder-name", node=node, args=(name,), confidence=HIGH)


def register(linter: PyLinter) -> None:
    linter.register_checker(DunderChecker(linter))
