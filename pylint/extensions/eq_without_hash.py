# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""This is the remnant of the python3 checker.

It was removed because the transition from python 2 to python3 is
behind us, but some checks are still useful in python3 after all.
See https://github.com/pylint-dev/pylint/issues/5025
"""

from astroid import nodes
from astroid.brain.brain_dataclasses import DATACLASS_MODULES

from pylint import checkers, interfaces
from pylint.checkers import utils
from pylint.lint import PyLinter


class EqWithoutHash(checkers.BaseChecker):
    name = "eq-without-hash"

    msgs = {
        "W1641": (
            "Implementing __eq__ without also implementing __hash__",
            "eq-without-hash",
            "Used when a class implements __eq__ but not __hash__. Objects get "
            "None as their default __hash__ implementation if they also implement __eq__.",
        ),
        "W1664": (
            "Dataclass field %r is included in __hash__ but excluded from __eq__",
            "dataclass-field-hash-mismatch",
            "Used when a dataclass field sets compare=False and hash=True while "
            "the dataclass generates both __eq__ and __hash__. The generated "
            "__eq__ ignores the field but the generated __hash__ includes it, "
            "so two equal instances can end up with different hashes.",
        ),
    }

    @utils.only_required_for_messages(
        "eq-without-hash",
        "dataclass-field-hash-mismatch",
    )
    def visit_classdef(self, node: nodes.ClassDef) -> None:
        locals_and_methods = set(node.locals).union(x.name for x in node.mymethods())
        if "__eq__" in locals_and_methods and "__hash__" not in locals_and_methods:
            self.add_message("eq-without-hash", node=node, confidence=interfaces.HIGH)
        self._check_dataclass_hash_fields(node)

    def _check_dataclass_hash_fields(self, node: nodes.ClassDef) -> None:
        """Warn about dataclass fields that are hashed but not compared."""
        if not self._generates_eq_and_hash(node):
            return
        for assign in node.body:
            if not (
                isinstance(assign, nodes.AnnAssign)
                and isinstance(assign.target, nodes.AssignName)
            ):
                continue
            if self._is_class_var_or_init_var(assign.annotation):
                continue
            value = assign.value
            if not (isinstance(value, nodes.Call) and self._is_field_call(value)):
                continue
            compare = self._const_bool(self._keyword(value, "compare"), default=True)
            hashed = self._const_bool(self._keyword(value, "hash"), default=None)
            if compare is False and hashed is True:
                self.add_message(
                    "dataclass-field-hash-mismatch",
                    node=assign,
                    args=(assign.target.name,),
                    confidence=interfaces.HIGH,
                )

    def _generates_eq_and_hash(self, node: nodes.ClassDef) -> bool:
        """Return whether the dataclass decorator generates __eq__ and __hash__.

        Dataclasses only generate a __hash__ method when ``eq`` is enabled and
        either ``frozen`` or ``unsafe_hash`` is set. Unknown keyword values are
        treated as undecidable, so the check stays quiet for them.
        """
        if not node.is_dataclass:
            return False
        assert node.decorators is not None
        for decorator in node.decorators.nodes:
            call = decorator if isinstance(decorator, nodes.Call) else None
            target = call.func if call is not None else decorator
            inferred = utils.safe_infer(target)
            if not (
                isinstance(inferred, nodes.FunctionDef)
                and inferred.name == "dataclass"
                and inferred.root().name in DATACLASS_MODULES
            ):
                continue
            keywords = {kw.arg: kw.value for kw in call.keywords} if call else {}
            eq = self._const_bool(keywords.get("eq"), default=True)
            frozen = self._const_bool(keywords.get("frozen"), default=False)
            unsafe_hash = self._const_bool(keywords.get("unsafe_hash"), default=False)
            return eq is True and (frozen is True or unsafe_hash is True)
        return False  # pragma: no cover - is_dataclass implies a dataclass decorator

    @staticmethod
    def _is_field_call(call: nodes.Call) -> bool:
        inferred = utils.safe_infer(call.func)
        return (
            isinstance(inferred, nodes.FunctionDef)
            and inferred.name == "field"
            and inferred.root().name in DATACLASS_MODULES
        )

    @staticmethod
    def _keyword(call: nodes.Call, name: str) -> nodes.NodeNG | None:
        for keyword in call.keywords:
            if keyword.arg == name:
                return keyword.value
        return None

    @staticmethod
    def _const_bool(node: nodes.NodeNG | None, default: bool | None) -> bool | None:
        if node is None:
            return default
        if isinstance(node, nodes.Const) and isinstance(node.value, bool):
            return node.value
        return None

    @staticmethod
    def _is_class_var_or_init_var(annotation: nodes.NodeNG) -> bool:
        if isinstance(annotation, nodes.Const) and isinstance(annotation.value, str):
            # A string annotation may be a forward reference to ClassVar or
            # InitVar. Dataclasses cannot resolve it here, so skip it to avoid
            # a false positive.
            return "ClassVar" in annotation.value or "InitVar" in annotation.value
        if isinstance(annotation, nodes.Subscript):
            annotation = annotation.value
        if isinstance(annotation, nodes.Name):
            return annotation.name in {"ClassVar", "InitVar"}
        if isinstance(annotation, nodes.Attribute):
            return annotation.attrname in {"ClassVar", "InitVar"}
        return False


def register(linter: PyLinter) -> None:
    linter.register_checker(EqWithoutHash(linter))
