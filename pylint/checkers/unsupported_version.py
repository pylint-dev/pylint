# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Checker for code that disagrees with the py-version setting."""

from __future__ import annotations

from typing import TYPE_CHECKING

from astroid import nodes

from pylint.checkers import BaseChecker
from pylint.checkers.utils import (
    REVERSED_COMPS,
    is_module_member,
    only_required_for_messages,
)
from pylint.interfaces import HIGH

if TYPE_CHECKING:
    from pylint.lint import PyLinter


def _oldest_supported_value(
    node: nodes.NodeNG, py_version: tuple[int, ...]
) -> tuple[int | tuple[int, ...], bool] | None:
    """Return the value of node at py-version, if node is ``sys.version_info``.

    The boolean is True when zeros can be appended to the value to compare it with a
    longer tuple. ``sys.version_info`` has more parts than py-version gives, but a
    bounded slice of it has exactly as many parts as it keeps.
    """
    if is_module_member(node, "sys.version_info"):
        return py_version, True
    if isinstance(node, nodes.Attribute) and is_module_member(
        node.expr, "sys.version_info"
    ):
        return (py_version[0], False) if node.attrname == "major" else None
    if not (
        isinstance(node, nodes.Subscript)
        and is_module_member(node.value, "sys.version_info")
    ):
        return None
    index = node.slice
    if isinstance(index, nodes.Const):
        return (py_version[0], False) if index.value == 0 else None
    if not isinstance(index, nodes.Slice) or index.step is not None:
        return None
    if index.lower is not None and not (
        isinstance(index.lower, nodes.Const) and index.lower.value == 0
    ):
        return None
    if index.upper is None:
        return py_version, True
    if isinstance(index.upper, nodes.Const) and isinstance(index.upper.value, int):
        # The slice keeps exactly this many parts. Only major, minor and micro are
        # integers, and the ones py-version omits are 0. Keeping fewer parts than
        # the slice still gives a lower bound, as a prefix never compares greater.
        return (*py_version, 0, 0, 0)[: min(index.upper.value, 3)], False
    return None


def _version_constant(node: nodes.NodeNG) -> int | tuple[int, ...] | None:
    """Return the integer or integer tuple literal that node is, if any."""
    if isinstance(node, nodes.Const):
        return node.value if isinstance(node.value, int) else None
    if not isinstance(node, nodes.Tuple) or not node.elts:
        return None
    values = []
    for element in node.elts:
        if not isinstance(element, nodes.Const) or not isinstance(element.value, int):
            return None
        values.append(element.value)
    return tuple(values)


def _constant_comparison_result(
    operator: str, oldest: tuple[int, ...], constant: tuple[int, ...]
) -> str | None:
    """Return the outcome shared by every supported interpreter, if any."""
    if operator in {">=", "<"}:
        decided = oldest >= constant
    else:
        decided = oldest > constant
    if not decided:
        return None
    return "True" if operator in {">=", ">", "!="} else "False"


class UnsupportedVersionChecker(BaseChecker):
    """Checker for code that disagrees with the py-version setting."""

    name = "unsupported_version"
    msgs = {
        "W2601": (
            "F-strings are not supported by all versions included in the py-version setting",
            "using-f-string-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.6 and pylint encounters "
            "an f-string.",
        ),
        "W2602": (
            "typing.final is not supported by all versions included in the py-version setting",
            "using-final-decorator-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.8 and pylint encounters "
            "a ``typing.final`` decorator.",
        ),
        "W2603": (
            "Exception groups are not supported by all versions included in the py-version setting",
            "using-exception-groups-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.11 and pylint encounters "
            "``except*`` or `ExceptionGroup``.",
        ),
        "W2604": (
            "Generic type syntax (PEP 695) is not supported by all versions included in the py-version setting",
            "using-generic-type-syntax-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.12 and pylint encounters "
            "generic type syntax.",
        ),
        "W2605": (
            "Assignment expression is not supported by all versions included in the py-version setting",
            "using-assignment-expression-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.8 and pylint encounters "
            "an assignment expression (walrus) operator.",
        ),
        "W2606": (
            "Positional-only arguments are not supported by all versions included in the py-version setting",
            "using-positional-only-args-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.8 and pylint encounters "
            "positional-only arguments.",
        ),
        "W2607": (
            "Unpacking in comprehensions is not supported by all versions included in the py-version setting",
            "using-comprehension-unpacking-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.15 and pylint encounters "
            "the ``*`` or ``**`` unpacking added by PEP 798 in a comprehension.",
        ),
        "W2608": (
            "Lazy imports are not supported by all versions included in the py-version setting",
            "using-lazy-import-in-unsupported-version",
            "Used when the py-version set by the user is lower than 3.15 and pylint encounters "
            "the ``lazy`` import added by PEP 810.",
        ),
        "W2609": (
            "'%s' is always %s for the Python versions supported by py-version (%s)",
            "useless-version-check",
            "Emitted when a ``sys.version_info`` comparison can only have one outcome "
            "for the interpreters allowed by the py-version setting, so the branch it "
            "guards is dead code.",
        ),
    }

    def open(self) -> None:
        """Initialize visit variables and statistics."""
        py_version = self.linter.config.py_version
        self._py_version = py_version
        self._py_version_string = ".".join(str(part) for part in py_version)
        self._py36_plus = py_version >= (3, 6)
        self._py38_plus = py_version >= (3, 8)
        self._py311_plus = py_version >= (3, 11)
        self._py312_plus = py_version >= (3, 12)
        self._py315_plus = py_version >= (3, 15)

    @only_required_for_messages("useless-version-check")
    def visit_compare(self, node: nodes.Compare) -> None:
        """Check ``sys.version_info`` comparisons that py-version already decides."""
        if len(node.ops) != 1:
            return
        operator, right = node.ops[0]
        if operator not in REVERSED_COMPS:
            return

        supported = _oldest_supported_value(node.left, self._py_version)
        constant = _version_constant(right)
        if supported is None or constant is None:
            # I.e. ``(3, 8) <= sys.version_info``
            supported = _oldest_supported_value(right, self._py_version)
            constant = _version_constant(node.left)
            operator = REVERSED_COMPS[operator]
        if supported is None:
            return
        value, can_pad = supported

        match value, constant:
            case (tuple() as oldest, tuple() as expected):
                if can_pad:
                    # py-version omits the parts it does not constrain: 3.10 means 3.10.0
                    oldest += (0,) * (len(expected) - len(oldest))
            case (int() as oldest_int, int() as expected_int):
                oldest, expected = (oldest_int,), (expected_int,)
            case _:
                # Not a version comparison, or a tuple compared with an int (TypeError)
                return

        result = _constant_comparison_result(operator, oldest, expected)
        if result is None:
            return
        self.add_message(
            "useless-version-check",
            node=node,
            args=(node.as_string(), result, self._py_version_string),
            confidence=HIGH,
        )

    @only_required_for_messages("using-f-string-in-unsupported-version")
    def visit_joinedstr(self, node: nodes.JoinedStr) -> None:
        """Check f-strings."""
        if not self._py36_plus:
            self.add_message(
                "using-f-string-in-unsupported-version", node=node, confidence=HIGH
            )

    @only_required_for_messages("using-assignment-expression-in-unsupported-version")
    def visit_namedexpr(self, node: nodes.JoinedStr) -> None:
        if not self._py38_plus:
            self.add_message(
                "using-assignment-expression-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-positional-only-args-in-unsupported-version")
    def visit_arguments(self, node: nodes.Arguments) -> None:
        if not self._py38_plus and node.posonlyargs:
            self.add_message(
                "using-positional-only-args-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-final-decorator-in-unsupported-version")
    def visit_decorators(self, node: nodes.Decorators) -> None:
        """Check decorators."""
        self._check_typing_final(node)

    def _check_typing_final(self, node: nodes.Decorators) -> None:
        """Add a message when the `typing.final` decorator is used and the
        py-version is lower than 3.8.
        """
        if self._py38_plus:
            return

        decorators = [
            decorator
            for decorator in node.get_children()
            if is_module_member(decorator, "typing.final")
        ]

        for decorator in decorators:
            self.add_message(
                "using-final-decorator-in-unsupported-version",
                node=decorator,
                confidence=HIGH,
            )

    @only_required_for_messages("using-exception-groups-in-unsupported-version")
    def visit_trystar(self, node: nodes.TryStar) -> None:
        if not self._py311_plus:
            self.add_message(
                "using-exception-groups-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-exception-groups-in-unsupported-version")
    def visit_excepthandler(self, node: nodes.ExceptHandler) -> None:
        if (
            not self._py311_plus
            and isinstance(node.type, nodes.Name)
            and node.type.name == "ExceptionGroup"
        ):
            self.add_message(
                "using-exception-groups-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-exception-groups-in-unsupported-version")
    def visit_raise(self, node: nodes.Raise) -> None:
        if (
            not self._py311_plus
            and isinstance(node.exc, nodes.Call)
            and isinstance(node.exc.func, nodes.Name)
            and node.exc.func.name == "ExceptionGroup"
        ):
            self.add_message(
                "using-exception-groups-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-generic-type-syntax-in-unsupported-version")
    def visit_typealias(self, node: nodes.TypeAlias) -> None:
        if not self._py312_plus:
            self.add_message(
                "using-generic-type-syntax-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-generic-type-syntax-in-unsupported-version")
    def visit_typevar(self, node: nodes.TypeVar) -> None:
        if not self._py312_plus:
            self.add_message(
                "using-generic-type-syntax-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-generic-type-syntax-in-unsupported-version")
    def visit_typevartuple(self, node: nodes.TypeVarTuple) -> None:
        if not self._py312_plus:
            self.add_message(
                "using-generic-type-syntax-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-comprehension-unpacking-in-unsupported-version")
    def visit_listcomp(self, node: nodes.ListComp) -> None:
        self._check_comprehension_unpacking(node)

    @only_required_for_messages("using-comprehension-unpacking-in-unsupported-version")
    def visit_setcomp(self, node: nodes.SetComp) -> None:
        self._check_comprehension_unpacking(node)

    @only_required_for_messages("using-comprehension-unpacking-in-unsupported-version")
    def visit_generatorexp(self, node: nodes.GeneratorExp) -> None:
        self._check_comprehension_unpacking(node)

    def _check_comprehension_unpacking(
        self, node: nodes.ListComp | nodes.SetComp | nodes.GeneratorExp
    ) -> None:
        """Add a message for ``[*element for element in elements]`` when the
        py-version is lower than 3.15.
        """
        if not self._py315_plus and isinstance(node.elt, nodes.Starred):
            self.add_message(
                "using-comprehension-unpacking-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-comprehension-unpacking-in-unsupported-version")
    def visit_dictcomp(self, node: nodes.DictComp) -> None:
        """Add a message for ``{**element for element in elements}``.

        astroid represents that unpacking with a ``DictUnpack`` key.
        """
        if not self._py315_plus and isinstance(node.key, nodes.DictUnpack):
            self.add_message(
                "using-comprehension-unpacking-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )

    @only_required_for_messages("using-lazy-import-in-unsupported-version")
    def visit_import(self, node: nodes.Import) -> None:
        self._check_lazy_import(node)

    @only_required_for_messages("using-lazy-import-in-unsupported-version")
    def visit_importfrom(self, node: nodes.ImportFrom) -> None:
        self._check_lazy_import(node)

    def _check_lazy_import(self, node: nodes.Import | nodes.ImportFrom) -> None:
        """Add a message for ``lazy import elements`` when the py-version is
        lower than 3.15.
        """
        if not self._py315_plus and node.is_lazy:
            self.add_message(
                "using-lazy-import-in-unsupported-version",
                node=node,
                confidence=HIGH,
            )


def register(linter: PyLinter) -> None:
    linter.register_checker(UnsupportedVersionChecker(linter))
