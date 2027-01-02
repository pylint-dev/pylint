"""Tests for possibly-unused-argument."""
# pylint: disable=missing-docstring,too-few-public-methods,unnecessary-lambda,line-too-long


def with_locals(first, second):  # [possibly-unused-argument]
    print(first)
    return locals()


def with_locals_on_one_line(arg): return locals()  # [possibly-unused-argument, multiple-statements]


async def async_with_locals(arg):  # [possibly-unused-argument]
    return locals()


def star_arguments(*args, key=None, **kwargs):  # [possibly-unused-argument, possibly-unused-argument, possibly-unused-argument]
    return locals()


def without_locals(arg):  # [unused-argument]
    return 1


# These locals() calls do not return the arguments of the function
def locals_in_default(arg=locals()):  # [unused-argument]
    return 1


def locals_in_lambda(arg):  # [unused-argument]
    return lambda: locals()


def locals_in_nested_function(arg):  # [unused-argument]
    def inner():
        return locals()
    return inner


def custom_locals(arg, locals):  # [unused-argument, redefined-builtin]
    return locals()


class Fruit:
    def method(self, color):  # [possibly-unused-argument]
        return locals()

    def used(self, color):
        print(color)
        return locals()


def ignored(_arg):
    return locals()
