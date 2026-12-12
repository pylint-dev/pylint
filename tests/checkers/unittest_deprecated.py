# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

from unittest.mock import patch

import astroid

from pylint.checkers import BaseChecker, DeprecatedMixin
from pylint.interfaces import INFERENCE, UNDEFINED
from pylint.testutils import CheckerTestCase, MessageTest


class _DeprecatedChecker(DeprecatedMixin, BaseChecker):
    name = "deprecated"

    def deprecated_methods(self) -> set[str]:
        return {"deprecated_func", ".Deprecated.deprecated_method"}

    def deprecated_modules(self) -> set[str]:
        return {"deprecated_module"}

    def deprecated_classes(self, module: str) -> list[str]:
        return ["DeprecatedClass"] if module == "deprecated" else []

    def deprecated_arguments(
        self, method: str
    ) -> tuple[tuple[int | None, str], ...] | tuple[tuple[int, str], tuple[int, str]]:
        if method == "myfunction1":
            # def myfunction1(arg1, deprecated_arg1='spam')
            return ((1, "deprecated_arg1"),)
        if method == "myfunction2":
            # def myfunction2(arg1, deprecated_arg1, arg2='foo', deprecated_arg2='spam'))
            return ((1, "deprecated_arg1"), (3, "deprecated_arg2"))
        if method == "myfunction3":
            # def myfunction1(arg1, *, deprecated_arg1='spam')
            return ((None, "deprecated_arg1"),)
        if method == ".MyClass.mymethod1":
            # def mymethod1(self, arg1, deprecated_arg1=None)
            return ((1, "deprecated_arg1"),)
        if method == ".MyClass.mymethod2":
            # def mymethod2(self, arg1, deprecated_arg1='bar', arg2='foo', deprecated_arg2='spam'))
            return ((1, "deprecated_arg1"), (3, "deprecated_arg2"))
        if method == ".MyClass.mymethod3":
            # def mymethod1(self, arg1, *, deprecated_arg1=None)
            return ((None, "deprecated_arg1"),)
        if method == ".MyClass":
            # def __init__(self, deprecated_arg=None)
            return ((0, "deprecated_arg"),)
        return ()

    def deprecated_decorators(self) -> set[str]:
        return {".deprecated_decorator"}

    def deprecated_attributes(self) -> set[str]:
        return {".DeprecatedClass.deprecated_attribute"}

    def deprecated_attribute_replacements(self) -> dict[str, str]:
        return {
            ".DeprecatedClass.deprecated_attribute": ".DeprecatedClass.new_attribute"
        }


# pylint: disable-next = too-many-public-methods
class TestDeprecatedChecker(CheckerTestCase):
    CHECKER_CLASS = _DeprecatedChecker

    def test_deprecated_attribute(self) -> None:
        # Tests detecting deprecated attribute
        node = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42

        obj = DeprecatedClass()
        obj.deprecated_attribute
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-attribute",
                args=(".DeprecatedClass.deprecated_attribute",),
                node=node,
                confidence=INFERENCE,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=24,
            )
        ):
            self.checker.visit_attribute(node)

    def test_deprecated_attribute_inherited(self) -> None:
        # An inherited deprecated attribute is reported, on the instance and
        # on the class, with the name of the class defining it
        first, second = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42

        class Child(DeprecatedClass):
            pass

        class GrandChild(Child):
            def read(self):
                return self.deprecated_attribute  #@

        GrandChild.deprecated_attribute  #@
        """)
        for node in (first.value, second):
            with self.assertAddsMessages(
                MessageTest(
                    msg_id="deprecated-attribute",
                    args=(".DeprecatedClass.deprecated_attribute",),
                    node=node,
                    confidence=INFERENCE,
                ),
                ignore_position=True,
            ):
                self.checker.visit_attribute(node)

    def test_deprecated_attribute_overridden(self) -> None:
        # A subclass defining the name overrides the deprecated attribute
        node = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42

        class Child(DeprecatedClass):
            @property
            def deprecated_attribute(self):
                return 0

        class GrandChild(Child):
            pass

        GrandChild().deprecated_attribute  #@
        """)
        with self.assertNoMessages():
            self.checker.visit_attribute(node)

    def test_deprecated_attribute_assigned_and_deleted(self) -> None:
        # Setting or deleting a deprecated attribute is reported too
        assign, delete = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42

        class Child(DeprecatedClass):
            def __init__(self):
                self.deprecated_attribute = 0  #@

            def reset(self):
                del self.deprecated_attribute  #@
        """)
        assign_node = assign.targets[0]
        delete_node = delete.targets[0]
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-attribute",
                args=(".DeprecatedClass.deprecated_attribute",),
                node=assign_node,
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_assignattr(assign_node)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-attribute",
                args=(".DeprecatedClass.deprecated_attribute",),
                node=delete_node,
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_delattr(delete_node)

    def test_deprecated_attribute_kept_in_sync(self) -> None:
        # Setting or deleting a deprecated attribute is not reported when its
        # replacement is set or deleted too, in the same function
        assign, delete = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42
            new_attribute = 42

        class Child(DeprecatedClass):
            def __init__(self, other):
                self.deprecated_attribute = 0  #@
                self.new_attribute = 0
                other.new_attribute = 0

            def reset(self):
                del self.deprecated_attribute  #@
                del unknown().new_attribute
                del self.new_attribute
        """)
        with self.assertNoMessages():
            self.checker.visit_assignattr(assign.targets[0])
            self.checker.visit_delattr(delete.targets[0])

    def test_deprecated_attribute_replacement_elsewhere(self) -> None:
        # The replacement handled in another way, or in another function,
        # does not excuse setting or deleting the deprecated attribute
        assign, delete = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42
            new_attribute = 42

        class Child(DeprecatedClass):
            def __init__(self):
                self.deprecated_attribute = 0  #@
                del self.new_attribute

            def reset(self):
                del self.deprecated_attribute  #@

                def nested():
                    del self.new_attribute

                return nested
        """)
        for node, visit in (
            (assign.targets[0], self.checker.visit_assignattr),
            (delete.targets[0], self.checker.visit_delattr),
        ):
            with self.assertAddsMessages(
                MessageTest(
                    msg_id="deprecated-attribute",
                    args=(".DeprecatedClass.deprecated_attribute",),
                    node=node,
                    confidence=INFERENCE,
                ),
                ignore_position=True,
            ):
                visit(node)

    def test_deprecated_attribute_uninferable(self) -> None:
        # Nothing is reported when the object cannot be inferred to a module,
        # a class or an instance
        node = astroid.extract_node("""
        def unknown():
            return undefined_name

        unknown().deprecated_attribute  #@
        """)
        with self.assertNoMessages():
            self.checker.visit_attribute(node)

    def test_deprecated_attribute_other_name_is_not_inferred(self) -> None:
        # Inference is costly: an attribute whose name matches no deprecated
        # attribute is skipped without inferring the object it is read from
        node = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42
            other_attribute = 42

        obj = DeprecatedClass()
        obj.other_attribute  #@
        """)
        with patch("pylint.checkers.deprecated.safe_infer") as safe_infer:
            with self.assertNoMessages():
                self.checker.visit_attribute(node)
        safe_infer.assert_not_called()

    def test_deprecated_attribute_same_name_on_unrelated_class(self) -> None:
        # The name matches a deprecated attribute, but no class of the object
        # defines it: it is an instance attribute of an unrelated class
        node = astroid.extract_node("""
        class Unrelated:
            def __init__(self):
                self.deprecated_attribute = 42

        obj = Unrelated()
        obj.deprecated_attribute  #@
        """)
        with self.assertNoMessages():
            self.checker.visit_attribute(node)

    def test_deprecated_function(self) -> None:
        # Tests detecting deprecated function
        node = astroid.extract_node("""
        def deprecated_func():
            pass

        deprecated_func()
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-method",
                args=("deprecated_func",),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=17,
            )
        ):
            self.checker.visit_call(node)

    def test_deprecated_method(self) -> None:
        # Tests detecting deprecated method
        node = astroid.extract_node("""
        class Deprecated:
            def deprecated_method():
                pass

        d = Deprecated()
        d.deprecated_method()
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-method",
                args=("deprecated_method",),
                node=node,
                confidence=UNDEFINED,
                line=7,
                col_offset=0,
                end_line=7,
                end_col_offset=21,
            )
        ):
            self.checker.visit_call(node)

    def test_deprecated_method_alias(self) -> None:
        # Tests detecting deprecated method defined as alias
        node = astroid.extract_node("""
        class Deprecated:
            def deprecated_method(self):
                pass

            new_name = deprecated_method

        d = Deprecated()
        d.new_name()
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-method",
                args=("new_name",),
                node=node,
                confidence=UNDEFINED,
                line=9,
                col_offset=0,
                end_line=9,
                end_col_offset=12,
            )
        ):
            self.checker.visit_call(node)

    def test_not_deprecated(self) -> None:
        # Tests detecting method is NOT deprecated when alias name is a deprecated name
        node = astroid.extract_node("""
        class Deprecated:
            def not_deprecated(self):
                pass

            deprecated_method = not_deprecated

        d = Deprecated()
        d.deprecated_method()
        """)
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_no_message(self) -> None:
        # Tests not raising error when no deprecated functions/methods are present.
        node = astroid.extract_node("""
        class MyClass:
            def mymethod():
                pass

        MyClass().mymethod()

        def myfunc():
            pass

        myfunc()
        """)
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_function_deprecated_arg(self) -> None:
        # Tests raising error when calling function with deprecated argument
        node = astroid.extract_node("""
        def myfunction1(arg1, deprecated_arg1='spam'):
            pass

        myfunction1(None, 'deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "myfunction1"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=31,
            )
        ):
            self.checker.visit_call(node)

    def test_function_deprecated_kwarg(self) -> None:
        # Tests raising error when calling function with deprecated keyword argument
        node = astroid.extract_node("""
        def myfunction1(arg1, deprecated_arg1='spam'):
            pass

        myfunction1(None, deprecated_arg1='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "myfunction1"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=47,
            )
        ):
            self.checker.visit_call(node)

    def test_function_deprecated_not_used(self) -> None:
        # Tests raising error when calling function without deprecated argument
        node = astroid.extract_node("""
        def myfunction1(arg1, deprecated_arg1='spam'):
            pass

        myfunction1(None)
        """)
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_function_deprecated_kwarg_only(self) -> None:
        # Tests raising error when calling function with deprecated keyword only argument
        node = astroid.extract_node("""
        def myfunction3(arg1, *, deprecated_arg1='spam'):
            pass

        myfunction3(None, deprecated_arg1='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "myfunction3"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=47,
            )
        ):
            self.checker.visit_call(node)

    def test_method_deprecated_arg(self) -> None:
        # Tests raising error when calling method with deprecated argument
        node = astroid.extract_node("""
        class MyClass:
            def mymethod1(self, arg1, deprecated_arg1):
                pass

        MyClass().mymethod1(None, 'deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "mymethod1"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=39,
            )
        ):
            self.checker.visit_call(node)

    def test_method_deprecated_kwarg(self) -> None:
        # Tests raising error when calling method with deprecated keyword argument
        node = astroid.extract_node("""
        class MyClass:
            def mymethod1(self, arg1, deprecated_arg1):
                pass

        MyClass().mymethod1(None, deprecated_arg1='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "mymethod1"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=55,
            )
        ):
            self.checker.visit_call(node)

    def test_method_deprecated_not_used(self) -> None:
        # Tests raising error when calling method without deprecated argument
        node = astroid.extract_node("""
        class MyClass:
            def mymethod1(self, arg1, deprecated_arg1):
                pass

        MyClass().mymethod1(None)
        """)
        with self.assertNoMessages():
            self.checker.visit_call(node)

    def test_method_deprecated_kwarg_only(self) -> None:
        # Tests raising error when calling method with deprecated keyword only argument
        node = astroid.extract_node("""
        class MyClass:
            def mymethod3(self, arg1, *, deprecated_arg1):
                pass

        MyClass().mymethod3(None, deprecated_arg1='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "mymethod3"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=55,
            )
        ):
            self.checker.visit_call(node)

    def test_function_deprecated_arg_kwargs(self) -> None:
        # Tests raising error when calling function with deprecated argument
        # and keyword argument
        node = astroid.extract_node("""
        def myfunction2(arg1, deprecated_arg1, arg2='foo', deprecated_arg2='spam'):
            pass

        myfunction2(None, 'deprecated', deprecated_arg2='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "myfunction2"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=61,
            ),
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg2", "myfunction2"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=61,
            ),
        ):
            self.checker.visit_call(node)

    def test_function_deprecated_kwarg_kwarg(self) -> None:
        # Tests raising error when calling function with deprecated keyword arguments
        node = astroid.extract_node("""
        def myfunction2(arg1, deprecated_arg1, arg2='foo', deprecated_arg2='spam'):
            pass

        myfunction2(None, deprecated_arg1='deprecated', deprecated_arg2='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "myfunction2"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=77,
            ),
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg2", "myfunction2"),
                node=node,
                confidence=UNDEFINED,
                line=5,
                col_offset=0,
                end_line=5,
                end_col_offset=77,
            ),
        ):
            self.checker.visit_call(node)

    def test_method_deprecated_arg_kwargs(self) -> None:
        # Tests raising error when calling method with deprecated argument
        # and keyword argument
        node = astroid.extract_node("""
        class MyClass:
            def mymethod2(self, arg1, deprecated_arg1, arg2='foo', deprecated_arg2='spam'):
                pass

        MyClass().mymethod2(None, 'deprecated', deprecated_arg2='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "mymethod2"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=69,
            ),
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg2", "mymethod2"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=69,
            ),
        ):
            self.checker.visit_call(node)

    def test_method_deprecated_kwarg_kwarg(self) -> None:
        # Tests raising error when calling method with deprecated keyword arguments
        node = astroid.extract_node("""
        class MyClass:
            def mymethod2(self, arg1, deprecated_arg1, arg2='foo', deprecated_arg2='spam'):
                pass

        MyClass().mymethod2(None, deprecated_arg1='deprecated', deprecated_arg2='deprecated')
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg1", "mymethod2"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=85,
            ),
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg2", "mymethod2"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=85,
            ),
        ):
            self.checker.visit_call(node)

    def test_class_deprecated_arguments(self) -> None:
        node = astroid.extract_node("""
        class MyClass:
            def __init__(self, deprecated_arg=None):
                pass

        MyClass(5)
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-argument",
                args=("deprecated_arg", "MyClass"),
                node=node,
                confidence=UNDEFINED,
                line=6,
                col_offset=0,
                end_line=6,
                end_col_offset=10,
            )
        ):
            self.checker.visit_call(node)

    def test_deprecated_module(self) -> None:
        # Tests detecting deprecated module
        node = astroid.extract_node("""
        import deprecated_module
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-module",
                args="deprecated_module",
                node=node,
                confidence=UNDEFINED,
                line=2,
                col_offset=0,
                end_line=2,
                end_col_offset=24,
            )
        ):
            self.checker.visit_import(node)

    def test_deprecated_module_from(self) -> None:
        # Tests detecting deprecated module
        node = astroid.extract_node("""
        from deprecated_module import myfunction
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-module",
                args="deprecated_module",
                node=node,
                confidence=UNDEFINED,
                line=2,
                col_offset=0,
                end_line=2,
                end_col_offset=40,
            )
        ):
            self.checker.visit_importfrom(node)

    def test_deprecated_class_import_from(self) -> None:
        # Tests detecting deprecated class via import from
        node = astroid.extract_node("""
        from deprecated import DeprecatedClass
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-class",
                args=("DeprecatedClass", "deprecated"),
                node=node,
                confidence=UNDEFINED,
                line=2,
                col_offset=0,
                end_line=2,
                end_col_offset=38,
            )
        ):
            self.checker.visit_importfrom(node)

    def test_deprecated_class_import(self) -> None:
        # Tests detecting deprecated class via import
        node = astroid.extract_node("""
        import deprecated.DeprecatedClass
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-class",
                args=("DeprecatedClass", "deprecated"),
                node=node,
                confidence=UNDEFINED,
                line=2,
                col_offset=0,
                end_line=2,
                end_col_offset=33,
            )
        ):
            self.checker.visit_import(node)

    def test_deprecated_class_call(self) -> None:
        # Tests detecting deprecated class via call
        node = astroid.extract_node("""
        import deprecated
        deprecated.DeprecatedClass()
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-class",
                args=("DeprecatedClass", "deprecated"),
                node=node,
                confidence=UNDEFINED,
                line=3,
                col_offset=0,
                end_line=3,
                end_col_offset=28,
            )
        ):
            self.checker.visit_call(node)

    def test_deprecated_decorator(self) -> None:
        # Tests detecting deprecated decorator
        node = astroid.extract_node("""
        def deprecated_decorator(f):
            def wrapper():
                return f()
            return wrapper

        @deprecated_decorator #@
        def function():
            pass
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-decorator",
                args=".deprecated_decorator",
                node=node,
                confidence=UNDEFINED,
                line=7,
                col_offset=0,
                end_line=7,
                end_col_offset=21,
            )
        ):
            self.checker.visit_decorators(node)

    def test_deprecated_decorator_with_arguments(self) -> None:
        # Tests detecting deprecated decorator with arguments
        node = astroid.extract_node("""
        def deprecated_decorator(arg1, arg2):
            def wrapper(f):
                def wrapped():
                    return f()
                return wrapped
            return wrapper

        @deprecated_decorator(2, 3) #@
        def function():
            pass
        """)
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-decorator",
                args=".deprecated_decorator",
                node=node,
                confidence=UNDEFINED,
                line=9,
                col_offset=0,
                end_line=9,
                end_col_offset=27,
            )
        ):
            self.checker.visit_decorators(node)


class _DeprecatedAttributeChecker(DeprecatedMixin, BaseChecker):
    """A checker that gives no replacement for its deprecated attribute."""

    name = "deprecated-attribute-only"

    def deprecated_attributes(self) -> set[str]:
        return {".DeprecatedClass.deprecated_attribute"}


class TestDeprecatedAttributeWithoutReplacement(CheckerTestCase):
    CHECKER_CLASS = _DeprecatedAttributeChecker

    def test_deprecated_attribute_assigned(self) -> None:
        # Without a known replacement, setting the attribute is always reported
        assign = astroid.extract_node("""
        class DeprecatedClass:
            deprecated_attribute = 42
            new_attribute = 42

        class Child(DeprecatedClass):
            def __init__(self):
                self.deprecated_attribute = 0  #@
                self.new_attribute = 0
        """)
        node = assign.targets[0]
        with self.assertAddsMessages(
            MessageTest(
                msg_id="deprecated-attribute",
                args=(".DeprecatedClass.deprecated_attribute",),
                node=node,
                confidence=INFERENCE,
            ),
            ignore_position=True,
        ):
            self.checker.visit_assignattr(node)
