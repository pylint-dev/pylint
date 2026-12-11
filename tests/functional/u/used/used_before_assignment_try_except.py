# pylint: disable=missing-docstring,invalid-name,too-few-public-methods,redefined-builtin
"""Tests for used-before-assignment when a name defined in a try block is used
inside the try block and then again in an except or finally block.
"""


def used_in_try_and_except():
    """https://github.com/pylint-dev/pylint/issues/9941"""
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        print(x)  # [used-before-assignment]


def used_in_try_and_except_twice():
    """Multiple uses in except report only once."""
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        print(x)  # [used-before-assignment]
        print(x)


def used_in_try_and_finally():
    """Name defined and used in try is still uncertain in finally."""
    try:
        x = 1 / 0
        print(x)
    finally:
        print(x)  # [used-before-assignment]


def used_in_try_else_and_finally():
    """Use in else does not clear recheck for finally."""
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        pass
    else:
        print(x)
    finally:
        print(x)  # [used-before-assignment]


def used_in_try_and_defined_in_all_excepts_before_finally():
    """Safe when all except handlers define the name before finally."""
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        x = 0
    finally:
        print(x)
        print(x)


def used_in_try_and_defined_before_try():
    """Safe when unconditionally defined before try."""
    x = 0
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        print(x)


def used_in_try_and_conditionally_defined_before_try(cond):
    """Conditionally defined before try reports possibly-used-before-assignment."""
    if cond:
        x = 0
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        print(x)  # [possibly-used-before-assignment]


def used_in_try_and_defined_after_try():
    """Later definition after try does not hide uncertain try definition."""
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        print(x)  # [used-before-assignment]
    x = 2
    print(x)


def used_in_try_and_defined_in_except_before_use():
    """Safe when assigned in the except handler before use."""
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        x = 2
        print(x)


def used_in_try_with_bare_annotation_before_try():
    """Bare annotation before try does not supply a runtime value."""
    x: int
    try:
        x = 1 / 0
        print(x)
    except ZeroDivisionError:
        print(x)  # [used-before-assignment]


def builtin_name_with_bare_annotation():
    """Builtin shadowed only by a bare annotation has no value definition."""
    id: int
    print(id)


def class_defined_in_try():
    """Class defined and used in try is uncertain in except."""
    try:
        class Local:
            pass
        print(Local)
    except ZeroDivisionError:
        print(Local)  # [used-before-assignment]


def nested_try_outer_def_used_in_inner_try():
    """Outer try definition used in inner try is still uncertain in outer except."""
    try:
        x = 1 / 0
        try:
            print(x)
        except ValueError:
            pass
    except ZeroDivisionError:
        print(x)  # [used-before-assignment]


def try_wrapping_function_def():
    """Local inside a function defined in a try block belongs to the function scope."""
    try:
        def inner():
            x = 1
            print(x)
        inner()
    except ValueError:
        pass
