"""Tests for possibly-used-before-assignment with and-ed guard conditions (#9662)."""
# pylint: disable=missing-function-docstring,invalid-name,unused-variable


def basic_and_condition(a, b):
    if a:
        c = 123
    if a and b:
        print(c)
    if b and a:
        print(c)


def nested_and_conditions(a, b, d):
    if a:
        c = 123
    if (a and b) and d:
        print(c)

    if a and b:
        e = 456
    if a and b and d:
        print(e)


def missing_conjunct_still_warns(a, b, d):
    if a and b:
        c = 123
    if a and d:
        print(c)  # [possibly-used-before-assignment]


def or_condition_still_warns(a, b):
    if a:
        c = 123
    if a or b:
        print(c)  # [possibly-used-before-assignment]


def test_operand_order(a):
    if a:
        c = 123
    if a and c:
        pass

    if a:
        d = 456
    if d and a:  # [possibly-used-before-assignment]
        pass


def intervening_reassignment_warns(a, b):
    if a:
        c = 123
    a = not a
    if a and b:
        print(c)  # [possibly-used-before-assignment]


def walrus_reassignment_in_guard_warns(a, b):
    if a:
        c = 123
    if (a := True) and b:
        print(c)  # [possibly-used-before-assignment]


def walrus_guard_without_and_with_reassignment(b, get_flag):
    if flag := get_flag():
        c = 123
    if flag and b:
        print(c)

    if flag2 := get_flag():
        d = 456
    flag2 = not flag2
    if flag2 and b:
        print(d)  # [possibly-used-before-assignment]


def else_branch_cases(a, b):
    if a:
        pass
    else:
        c = 123
    if a and b:
        print(c)  # [possibly-used-before-assignment]

    if a:
        d = 456
    if a and b:
        pass
    else:
        print(d)  # [possibly-used-before-assignment]


def ternary_ifexp_cases(a, b):
    if a:
        c = 123
    _ = c if a and b else 0

    if a:
        d = 456
    _ = 0 if a and b else d  # [possibly-used-before-assignment]


def walrus_reassignment_on_later_line_of_guard_warns(b, get_flag):
    if a := get_flag():
        c = 123
    if (b and
            (a := get_flag()) and
            a):
        print(c)  # [possibly-used-before-assignment]
