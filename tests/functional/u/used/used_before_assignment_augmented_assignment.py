"""``x += 1`` or ``del x`` after ``x`` was assigned in only one ``if`` branch is
reported like a plain read of ``x``.

https://github.com/pylint-dev/pylint/issues/9633
"""
# pylint: disable=invalid-name, missing-function-docstring, redefined-builtin
import random

MODULE_VALUE = 0


def augmented_assignment():
    if random.random():
        value = 1
    value += 1  # [possibly-used-before-assignment]
    return value


def augmented_assignment_shadowing_a_global():
    if random.random():
        MODULE_VALUE = 1  # pylint: disable=redefined-outer-name
    MODULE_VALUE += 1  # [possibly-used-before-assignment]


def deleted_after_conditional_assignment():
    if random.random():
        value = 1
    del value  # [possibly-used-before-assignment]


def augmented_assignment_before_conditional_assignment():
    value += 1  # [undefined-variable]
    if random.random():
        value = 1
    return value


def defined_in_all_branches():
    if random.random():
        value = 1
    else:
        value = 2
    value += 1
    return value


def augmented_assignment_guarded_by_name_error():
    if random.random():
        value = 1
    try:
        value += 1
    except NameError:
        value = 0
    return value


def augmented_assignment_never_defined():
    value += 1  # [undefined-variable]
    return value


# Unchanged: the assignment is not under an ``if``
def augmented_assignment_in_except_handler():
    try:
        value = int("1")
    except ValueError:
        value += 1  # [undefined-variable]
    return value


# Unchanged: builtin names
def builtin_augmented_assignment():
    if random.random():
        list = []
    list += [1]
