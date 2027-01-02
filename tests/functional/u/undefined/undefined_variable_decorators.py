"""Tests for undefined-variable related to decorators"""
# pylint: disable=missing-function-docstring, missing-class-docstring, too-few-public-methods
# pylint: disable=unnecessary-comprehension

# Test that class attributes are in scope for listcomp in decorator.
# Regression reported in https://github.com/pylint-dev/pylint/issues/511

def dec(inp):
    def inner(func):
        print(inp)
        return func
    return inner


class Cls:

    DATA = "foo"

    @dec([x for x in DATA])
    def fun(self):
        pass


# Regression tests for https://github.com/pylint-dev/pylint/issues/3641
# A method cannot reference itself in its own decorator list.
class Parent:
    @property
    def prop(self):
        raise NotImplementedError


class Child(Parent):
    @prop.getter  # [undefined-variable]
    def prop(self):  # [invalid-overridden-method]
        return 42


class SelfDecorated:
    @method  # [undefined-variable]
    def method(self):
        pass

    @dec(arg_method)  # [undefined-variable]
    def arg_method(self):
        pass

    @Parent.prop.getter
    def prop(self):
        return 42


def outer_decorator_scope():
    def inner_dec(func):
        return func

    class Nested:
        @inner_dec
        def inner_dec(self):
            pass

    return Nested


def outer_func_dec(func):
    return func


class OuterDecorated:
    @outer_func_dec
    def outer_func_dec(self):
        pass
