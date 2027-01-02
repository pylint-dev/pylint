# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import contextlib
from collections.abc import Callable, Iterator
from typing import Any

import astroid
from astroid import nodes
from astroid.context import InferenceContext
from astroid.manager import AstroidManager

from pylint.checkers import stdlib
from pylint.interfaces import HIGH, INFERENCE
from pylint.testutils import CheckerTestCase, MessageTest

_NodeNGT = type[nodes.NodeNG]


@contextlib.contextmanager
def _add_transform(
    manager: AstroidManager,
    node: _NodeNGT,
    transform: Callable[[_NodeNGT], _NodeNGT],
    predicate: Any | None = None,
) -> Iterator[None]:
    manager.register_transform(node, transform, predicate)
    try:
        yield
    finally:
        manager.unregister_transform(node, transform, predicate)


class TestStdlibChecker(CheckerTestCase):
    CHECKER_CLASS = stdlib.StdlibChecker

    def test_deprecated_no_qname_on_unexpected_nodes(self) -> None:
        """Test that we don't crash on nodes which don't have a qname method.

        While this test might seem weird since it uses a transform, it's actually testing a crash
        that happened in production, but there was no way to retrieve the code for which this
        occurred (how an AssignAttr got to be the result of a function inference beats me...)
        """

        def infer_func(
            inner_node: nodes.Name,
            context: InferenceContext | None = None,  # pylint: disable=unused-argument
        ) -> Iterator[nodes.AssignAttr]:
            new_node = nodes.AssignAttr(
                attrname="alpha",
                parent=inner_node,
                lineno=0,
                col_offset=0,
                end_lineno=0,
                end_col_offset=0,
            )
            yield new_node

        manager = astroid.MANAGER
        transform = astroid.inference_tip(infer_func)
        with _add_transform(manager, nodes.Name, transform):
            node = astroid.extract_node("""
            call_something()
            """)
            with self.assertNoMessages():
                self.checker.visit_call(node)


class TestPathJoinWithAbsolutePath(CheckerTestCase):
    CHECKER_CLASS = stdlib.StdlibChecker
    CONFIG = {"check_inferred_path_arguments": False}

    def test_os_path_join_literal_absolute_path(self) -> None:
        module = astroid.parse('import os\nos.path.join("x", "/foo")')
        node = next(module.nodes_of_class(nodes.Call))
        with self.assertAddsMessages(
            MessageTest(
                "path-join-with-absolute-path",
                line=2,
                node=node,
                confidence=HIGH,
            ),
            ignore_position=True,
        ):
            self.checker.visit_call(node)

    def test_os_path_join_first_argument_is_not_checked(self) -> None:
        module = astroid.parse('import os\nos.path.join("/foo")')
        node = next(module.nodes_of_class(nodes.Call))
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_inferred_path_ignored_by_default(self) -> None:
        module = astroid.parse('import os\nPATH = "/foo"\nos.path.join("x", PATH)')
        node = next(module.nodes_of_class(nodes.Call))
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_inferred_path_checked_when_option_enabled(self) -> None:
        self.linter.config.check_inferred_path_arguments = True
        module = astroid.parse('import os\nPATH = "/foo"\nos.path.join("x", PATH)')
        node = next(module.nodes_of_class(nodes.Call))
        with self.assertAddsMessages(
            MessageTest(
                "path-join-with-absolute-path",
                line=3,
                node=node,
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_call(node)

    def test_ambiguous_inferred_path_is_ignored(self) -> None:
        self.linter.config.check_inferred_path_arguments = True
        module = astroid.parse("""
import os
if condition:
    PATH = "/foo"
else:
    PATH = "/bar"
os.path.join("x", PATH)
""")
        node = next(module.nodes_of_class(nodes.Call))
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_pathlib_division_by_literal_absolute_path(self) -> None:
        module = astroid.parse('from pathlib import Path\nPath("x") / "/foo"')
        node = next(module.nodes_of_class(nodes.BinOp))
        with self.assertAddsMessages(
            MessageTest(
                "path-join-with-absolute-path",
                line=2,
                node=node,
                confidence=HIGH,
            ),
            ignore_position=True,
        ):
            self.checker.visit_binop(node)

    def test_string_division_is_not_checked(self) -> None:
        module = astroid.parse('from pathlib import Path\n"/foo" / Path("x")')
        node = next(module.nodes_of_class(nodes.BinOp))
        with self.assertNoMessages():
            self.checker.visit_binop(node)

    def test_other_operators_are_not_checked(self) -> None:
        module = astroid.parse('from pathlib import Path\nPath("x") + "/foo"')
        node = next(module.nodes_of_class(nodes.BinOp))
        with self.assertNoMessages():
            self.checker.visit_binop(node)
