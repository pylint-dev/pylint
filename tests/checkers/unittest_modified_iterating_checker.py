# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import astroid
from astroid import nodes

from pylint.checkers.modified_iterating_checker import ModifiedIterationChecker
from pylint.interfaces import INFERENCE
from pylint.testutils import CheckerTestCase, MessageTest


class TestModifiedIterationChecker(CheckerTestCase):
    CHECKER_CLASS = ModifiedIterationChecker
    checker: ModifiedIterationChecker

    def test_delete_non_delname_target_is_ignored(self) -> None:
        """Deleting a subscript or attribute target inside a loop is not a DelName."""
        for_node = astroid.extract_node("""
            items = [1, 2, 3]
            for item in items: #@
                del items[0]
        """)
        assert isinstance(for_node, nodes.For)
        with self.assertNoMessages():
            self.checker.visit_for(for_node)

    def test_delete_loop_var_on_non_mutable_iterable(self) -> None:
        """Deleting the loop variable when iterating a tuple emits no message."""
        for_node = astroid.extract_node("""
            items = (1, 2, 3)
            for item in items: #@
                del item
        """)
        assert isinstance(for_node, nodes.For)
        with self.assertNoMessages():
            self.checker.visit_for(for_node)

    def test_list_and_set_modification_messages(self) -> None:
        """Modifying an iterated list or set via a mutating method emits a message."""
        extracted = astroid.extract_node("""
            my_list = [1, 2]
            for x in my_list: #@
                my_list.append(x)

            my_set = {1, 2}
            for y in my_set: #@
                my_set.add(y)
        """)
        assert isinstance(extracted, list)
        list_loop, set_loop = extracted
        assert isinstance(list_loop, nodes.For)
        assert isinstance(set_loop, nodes.For)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="modified-iterating-list",
                node=list_loop.body[0],
                args=("my_list",),
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_for(list_loop)

        with self.assertAddsMessages(
            MessageTest(
                msg_id="modified-iterating-set",
                node=set_loop.body[0],
                args=("my_set",),
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_for(set_loop)

    def test_dict_modification_and_same_key_update(self) -> None:
        """Updating a different key emits modified-iterating-dict; same key does not."""
        extracted = astroid.extract_node("""
            my_dict = {"a": 1}
            for key in my_dict: #@
                my_dict[key] = 2

            for key in my_dict: #@
                my_dict["other"] = 2
        """)
        assert isinstance(extracted, list)
        same_key_loop, new_key_loop = extracted
        assert isinstance(same_key_loop, nodes.For)
        assert isinstance(new_key_loop, nodes.For)
        with self.assertNoMessages():
            self.checker.visit_for(same_key_loop)

        with self.assertAddsMessages(
            MessageTest(
                msg_id="modified-iterating-dict",
                node=new_key_loop.body[0],
                args=("my_dict",),
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_for(new_key_loop)

    def test_dict_cond_with_non_for_parent(self) -> None:
        """_modified_iterating_dict_cond handles an iter_obj whose parent is not For."""
        extracted = astroid.extract_node("""
            my_dict = {"a": 1}
            my_dict["b"] = 2 #@
            my_dict #@
        """)
        assert isinstance(extracted, list)
        assign_node, name_node = extracted
        assert isinstance(assign_node, nodes.Assign)
        assert isinstance(name_node, nodes.Name)
        assert self.checker._modified_iterating_dict_cond(assign_node, name_node)
