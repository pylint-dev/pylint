# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

from typing import TYPE_CHECKING

from astroid import nodes

from pylint import checkers, interfaces
from pylint.checkers import utils

if TYPE_CHECKING:
    from pylint.lint import PyLinter


_LIST_MODIFIER_METHODS = {"append", "remove"}
_SET_MODIFIER_METHODS = {"add", "clear", "discard", "pop", "remove"}


class ModifiedIterationChecker(checkers.BaseChecker):
    """Checks for modified iterators in for loops iterations.

    Currently supports `for` loops for Sets, Dictionaries and Lists.
    """

    name = "modified_iteration"

    msgs = {
        "W4701": (
            "Iterated list '%s' is being modified inside for loop body, consider iterating through a copy of it "
            "instead.",
            "modified-iterating-list",
            "Emitted when items are added or removed to a list being iterated through. "
            "Doing so can result in unexpected behaviour, that is why it is preferred to use a copy of the list.",
        ),
        "E4702": (
            "Iterated dict '%s' is being modified inside for loop body, iterate through a copy of it instead.",
            "modified-iterating-dict",
            "Emitted when items are added or removed to a dict being iterated through. "
            "Doing so raises a RuntimeError.",
        ),
        "E4703": (
            "Iterated set '%s' is being modified inside for loop body, iterate through a copy of it instead.",
            "modified-iterating-set",
            "Emitted when items are added or removed to a set being iterated through. "
            "Doing so raises a RuntimeError.",
        ),
    }

    options = ()

    @utils.only_required_for_messages(
        "modified-iterating-list", "modified-iterating-dict", "modified-iterating-set"
    )
    def visit_for(self, node: nodes.For) -> None:
        iter_obj = node.iter
        for body_node in node.body:
            self._modified_iterating_check_on_node_and_children(body_node, iter_obj)

    def _modified_iterating_check_on_node_and_children(
        self, body_node: nodes.NodeNG, iter_obj: nodes.NodeNG
    ) -> None:
        """See if node or any of its children raises modified iterating messages."""
        self._modified_iterating_check(body_node, iter_obj)
        for child in body_node.get_children():
            self._modified_iterating_check_on_node_and_children(child, iter_obj)

    def _modified_iterating_check(
        self, node: nodes.NodeNG, iter_obj: nodes.NodeNG
    ) -> None:
        msg_id = None
        if isinstance(node, nodes.Delete) and any(
            self._deleted_iteration_target_cond(t, iter_obj) for t in node.targets
        ):
            match utils.safe_infer(iter_obj):
                case nodes.List():
                    msg_id = "modified-iterating-list"
                case nodes.Dict():
                    msg_id = "modified-iterating-dict"
                case nodes.Set():
                    msg_id = "modified-iterating-set"
        elif not isinstance(iter_obj, (nodes.Name, nodes.Attribute)):
            pass
        elif self._modified_iterating_list_cond(node, iter_obj):
            msg_id = "modified-iterating-list"
        elif self._modified_iterating_dict_cond(node, iter_obj):
            msg_id = "modified-iterating-dict"
        elif self._modified_iterating_set_cond(node, iter_obj):
            msg_id = "modified-iterating-set"
        if msg_id:
            self.add_message(
                msg_id,
                node=node,
                args=(iter_obj.repr_name(),),
                confidence=interfaces.INFERENCE,
            )

    @staticmethod
    def _get_attribute_call(
        node: nodes.NodeNG,
    ) -> tuple[nodes.Attribute, nodes.Name] | None:
        match node:
            case nodes.Expr(
                value=nodes.Call(
                    func=nodes.Attribute(expr=nodes.Name() as expr) as func
                )
            ):
                return func, expr
        return None

    @staticmethod
    def _common_cond_list_set(
        expr: nodes.Name,
        iter_obj: nodes.Name | nodes.Attribute,
        infer_val: nodes.List | nodes.Set,
    ) -> bool:
        iter_obj_name = (
            iter_obj.attrname
            if isinstance(iter_obj, nodes.Attribute)
            else iter_obj.name
        )
        return bool(infer_val == utils.safe_infer(iter_obj)) and (
            expr.name == iter_obj_name
        )

    @staticmethod
    def _get_subscript_assign(
        node: nodes.NodeNG,
    ) -> tuple[nodes.Subscript, nodes.Name] | None:
        match node:
            case nodes.Assign(
                targets=[nodes.Subscript(value=nodes.Name() as value) as subscript, *_]
            ):
                return subscript, value
        return None

    def _modified_iterating_list_cond(
        self, node: nodes.NodeNG, iter_obj: nodes.Name | nodes.Attribute
    ) -> bool:
        attr_call = self._get_attribute_call(node)
        if attr_call is None:
            return False
        func, expr = attr_call
        infer_val = utils.safe_infer(expr)
        if not isinstance(infer_val, nodes.List):
            return False
        return (
            self._common_cond_list_set(expr, iter_obj, infer_val)
            and func.attrname in _LIST_MODIFIER_METHODS
        )

    def _modified_iterating_dict_cond(
        self, node: nodes.NodeNG, iter_obj: nodes.Name | nodes.Attribute
    ) -> bool:
        subscript_assign = self._get_subscript_assign(node)
        if subscript_assign is None:
            return False
        subscript, target_value = subscript_assign
        # Do not emit when merely updating the same key being iterated
        if (
            isinstance(iter_obj, nodes.Name)
            and iter_obj.name == target_value.name
            and isinstance(iter_obj.parent, nodes.For)
        ):
            for_target = iter_obj.parent.target
            if (
                isinstance(for_target, nodes.AssignName)
                and isinstance(subscript.slice, nodes.Name)
                and for_target.name == subscript.slice.name
            ):
                return False
        infer_val = utils.safe_infer(target_value)
        if not isinstance(infer_val, nodes.Dict):
            return False
        if infer_val != utils.safe_infer(iter_obj):
            return False
        if isinstance(iter_obj, nodes.Attribute):
            iter_obj_name = iter_obj.attrname
        else:
            iter_obj_name = iter_obj.name
        return bool(target_value.name == iter_obj_name)

    def _modified_iterating_set_cond(
        self, node: nodes.NodeNG, iter_obj: nodes.Name | nodes.Attribute
    ) -> bool:
        attr_call = self._get_attribute_call(node)
        if attr_call is None:
            return False
        func, expr = attr_call
        infer_val = utils.safe_infer(expr)
        if not isinstance(infer_val, nodes.Set):
            return False
        return (
            self._common_cond_list_set(expr, iter_obj, infer_val)
            and func.attrname in _SET_MODIFIER_METHODS
        )

    def _deleted_iteration_target_cond(
        self, node: nodes.NodeNG, iter_obj: nodes.NodeNG
    ) -> bool:
        if not (
            isinstance(node, nodes.DelName)
            and isinstance(iter_obj.parent, nodes.For)
            and isinstance(
                iter_obj.parent.target, (nodes.AssignName, nodes.BaseContainer)
            )
        ):
            return False
        return any(
            t == node.name
            for t in utils.find_assigned_names_recursive(iter_obj.parent.target)
        )


def register(linter: PyLinter) -> None:
    linter.register_checker(ModifiedIterationChecker(linter))
