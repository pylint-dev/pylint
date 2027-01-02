"""Detect problems with invalid operands used on invalid objects."""
# pylint: disable=missing-docstring,too-few-public-methods,invalid-name
# pylint: disable=unused-variable, use-dict-literal

import collections

import uninferable_decorators  # pylint: disable=import-error


class Implemented:
    def __invert__(self):
        return 42
    def __pos__(self):
        return 42
    def __neg__(self):
        return 42


def these_are_good():
    negative = -1
    negative1 = -1.0
    positive = +1
    positive2 = +1.0
    inverted = ~1
    not_int = not 1
    not_float = not 2.0
    not_string = not ""
    not_list = not []
    not_dict = not {}
    not_tuple = not (1, 2)
    inverted_instance = ~Implemented()
    positive_instance = +Implemented()
    negative_instance = -Implemented()
    not_instance = not Implemented()


def these_are_bad():
    invert_list = ~[] # [invalid-unary-operand-type]
    invert_tuple = ~() # [invalid-unary-operand-type]
    invert_dict = ~dict() # [invalid-unary-operand-type]
    invert_dict_1 = ~{} # [invalid-unary-operand-type]
    invert_set = ~set() # [invalid-unary-operand-type]
    neg_set = -set() # [invalid-unary-operand-type]
    neg_str = -"" # [invalid-unary-operand-type]
    invert_str = ~"" # [invalid-unary-operand-type]
    pos_str = +"" # [invalid-unary-operand-type]
    class A:
        pass
    invert_func = ~(lambda: None) # [invalid-unary-operand-type]
    invert_class = ~A # [invalid-unary-operand-type]
    invert_instance = ~A() # [invalid-unary-operand-type]
    invert_module = ~collections # [invalid-unary-operand-type]
    invert_float = ~2.0 # [invalid-unary-operand-type]


class NoArgumentSuper:
    def __init__(self):
        """https://github.com/pylint-dev/pylint/issues/8554"""
        if not isinstance(super(), float):
            pass


def plain_decorator(func):
    return func


class Condition:
    """Replace the decorated function with an instance that can be inverted."""
    def __init__(self, func):
        self.func = func

    def __invert__(self):
        return Condition(lambda: not self.func())


class Descriptor:
    def __init__(self, func):
        self.func = func

    def __get__(self, obj, owner):
        return self.func(obj)


@Condition
def is_done():
    return True


@uninferable_decorators.condition
def unknown_decorated():
    return True


@plain_decorator
def plain_decorated():
    return True


class DecoratedMethods:
    @Descriptor
    def descriptor(self):
        return 1

    @staticmethod
    def static():
        return 1

    def check(self):
        negative_descriptor = -self.descriptor
        negative_static = -self.static # [invalid-unary-operand-type]


# astroid infers a decorated function without looking at its decorators
inverted_class_decorated = ~is_done
inverted_unknown_decorated = ~unknown_decorated
inverted_plain_decorated = ~plain_decorated # [invalid-unary-operand-type]
