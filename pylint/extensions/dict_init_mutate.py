# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Check for use of dictionary mutation after initialization."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from astroid import nodes

from pylint.checkers import BaseChecker
from pylint.checkers.utils import only_required_for_messages, truncated_dict_suggestion
from pylint.interfaces import HIGH

if TYPE_CHECKING:
    from pylint.lint.pylinter import PyLinter


def _references_name(name: str, *exprs: nodes.NodeNG | None) -> bool:
    """Return whether evaluating any of the expressions reads the given name.

    A lambda's body only runs when the lambda is called, so only its default
    values count.
    """
    for expr in exprs:
        match expr:
            case None:
                continue
            case nodes.Name():
                if expr.name == name:
                    return True
            case nodes.Lambda():
                if _references_name(
                    name, *(expr.args.defaults or []), *(expr.args.kw_defaults or [])
                ):
                    return True
            case _:
                if _references_name(name, *expr.get_children()):
                    return True
    return False


class DictInitMutateChecker(BaseChecker):
    name = "dict-init-mutate"
    msgs = {
        "C3401": (
            "Declare all known key/values when initializing the dictionary: %s",
            "dict-init-mutate",
            "Dictionaries can be initialized with a single statement "
            "using dictionary literal syntax.",
        )
    }

    @only_required_for_messages("dict-init-mutate")
    def visit_assign(self, node: nodes.Assign) -> None:
        """
        Detect dictionary mutation immediately after initialization.

        At this time, detecting nested mutation is not supported.
        """
        match node:
            case nodes.Assign(
                targets=[nodes.AssignName(name=dict_name)],
                value=nodes.Dict() as dict_node,
            ):
                self._check_next_sibling(node, dict_name, dict_node, dict_name)

    @only_required_for_messages("dict-init-mutate")
    def visit_annassign(self, node: nodes.AnnAssign) -> None:
        """Detect dictionary mutation right after an annotated initialization."""
        match node:
            case nodes.AnnAssign(
                target=nodes.AssignName(name=dict_name),
                value=nodes.Dict() as dict_node,
            ):
                target = f"{dict_name}: {node.annotation.as_string()}"
                self._check_next_sibling(node, dict_name, dict_node, target)

    def _check_next_sibling(
        self,
        node: nodes.Assign | nodes.AnnAssign,
        dict_name: str,
        dict_node: nodes.Dict,
        target: str,
    ) -> None:

        next_sibling = node.next_sibling()
        match next_sibling:
            case nodes.Assign(
                targets=[nodes.Subscript(value=nodes.Name(name=name), slice=key_node)],
                value=val_node,
            ) if name == dict_name and not _references_name(
                dict_name, key_node, val_node
            ):
                suggestion = self._build_suggestion(
                    dict_name, dict_node, next_sibling, target
                )
                self.add_message(
                    "dict-init-mutate",
                    node=node,
                    args=(suggestion,),
                    confidence=HIGH,
                )

    @staticmethod
    def _build_suggestion(
        dict_name: str,
        dict_node: nodes.Dict,
        first_mutation: nodes.Assign,
        target: str,
    ) -> str:
        """Build a suggested dictionary literal from the init and subsequent
        mutations.
        """

        def _items() -> Iterator[str]:
            # Existing items from the dict literal
            for key, value in dict_node.items:
                if key is not None:
                    yield f"{key.as_string()}: {value.as_string()}"

            # Items from consecutive subscript assignments
            sibling: nodes.NodeNG | None = first_mutation
            while sibling is not None:
                match sibling:
                    case nodes.Assign(
                        targets=[
                            nodes.Subscript(value=nodes.Name(name=name), slice=key_node)
                        ],
                        value=val_node,
                    ) if name == dict_name and not _references_name(
                        dict_name, key_node, val_node
                    ):
                        yield f"{key_node.as_string()}: {val_node.as_string()}"
                    case _:
                        break
                sibling = sibling.next_sibling()

        return f"{target} = {truncated_dict_suggestion(_items())}"


def register(linter: PyLinter) -> None:
    linter.register_checker(DictInitMutateChecker(linter))
