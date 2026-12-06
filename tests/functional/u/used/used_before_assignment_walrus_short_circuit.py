"""Tests for possibly-used-before-assignment with short-circuited walrus expressions."""
# pylint: disable=missing-function-docstring,invalid-name,unused-variable
import random


def get_val():
    return random.random()


def while_or_short_circuit():
    enter_first = True
    while enter_first or (some_walrus := get_val()) < 0.9:
        print(some_walrus)  # [possibly-used-before-assignment]
        enter_first = False


def while_and_safe(flag):
    while flag and (val := get_val()) < 0.9:
        print(val)


def while_or_prior_assignment(flag):
    val = 0.0
    while flag or (val := get_val()) < 0.9:
        print(val)


def if_or_body_unsafe(flag):
    if flag or (val := get_val()) < 0.9:
        print(val)  # [possibly-used-before-assignment]


def if_and_body_safe(flag):
    if flag and (val := get_val()) < 0.9:
        print(val)


def if_or_else_safe(flag):
    if flag or (val := get_val()) < 0.9:
        pass
    else:
        print(val)


def if_and_else_unsafe(flag):
    if flag and (val := get_val()) < 0.9:
        pass
    else:
        print(val)  # [possibly-used-before-assignment]


def if_or_early_return_safe(flag):
    if flag or (val := get_val()):
        return
    print(val)


def if_and_early_return_unsafe(flag):
    if flag and (val := get_val()):
        return
    print(val)  # [possibly-used-before-assignment]


def if_or_fallthrough_unsafe(flag):
    if flag or (val := get_val()):
        pass
    print(val)  # [possibly-used-before-assignment]


def if_not_or_safe(flag):
    if not (flag or (val := get_val())):
        print(val)


def if_not_and_unsafe(flag):
    if not (flag and (val := get_val())):
        print(val)  # [possibly-used-before-assignment]


def if_leading_walrus_safe(flag):
    if (val := get_val()) or flag:
        print(val)
    if (val2 := get_val()) and flag:
        print(val2)
    if ((val3 := get_val()) or flag) == 1:
        print(val3)


def same_boolop_valid_and_invalid(flag):
    if flag and (val := get_val()) and val > 0:
        pass
    if (flag or (val2 := get_val())) and val2 > 0:  # [possibly-used-before-assignment]
        pass
    if (flag and (val3 := get_val())) or val3 > 0:  # [possibly-used-before-assignment]
        pass
    if (flag or (val4 := get_val())) or val4 > 0:
        pass
    if flag or ((val5 := get_val()) + val5):
        pass


def assert_short_circuit(flag):
    assert flag and (val := get_val())
    print(val)
    assert flag or (val2 := get_val())
    print(val2)  # [possibly-used-before-assignment]
    assert flag or (val3 := get_val()), val3  # [possibly-used-before-assignment]


def ifexp_short_circuit(flag):
    _ = val if (flag and (val := get_val())) else 0
    _ = val2 if (flag or (val2 := get_val())) else 0  # [possibly-used-before-assignment]
    _ = 0 if (flag or (val3 := get_val())) else val3
    _ = 0 if (flag and (val4 := get_val())) else val4  # [possibly-used-before-assignment]
    _ = 0 if (flag or (val5 := get_val())) else 1
    print(val5)  # [possibly-used-before-assignment]


def assign_and_unary_not(flag):
    _ = flag and (val := get_val())
    print(val)  # [possibly-used-before-assignment]
    _ = not (flag or (val2 := get_val()))
    print(val2)  # [possibly-used-before-assignment]
    if (val3 := get_val()) == 1:
        print(val3)


# The cases below are false positives: the variable is always defined when it
# is used. The same code with a plain assignment instead of a walrus emits
# nothing. They document the current behavior until they are fixed.


def else_branch_raises(flag):
    if flag and (val := get_val()):
        pass
    else:
        raise ValueError
    # False positive: the else branch always raises.
    print(val)  # [possibly-used-before-assignment]


def body_calls_noreturn_function(flag):
    import sys  # pylint: disable=import-outside-toplevel

    if flag or not (val := get_val()):
        sys.exit(1)
    # False positive: sys.exit() never returns.
    print(val)  # [possibly-used-before-assignment]


def for_else_break(items):
    for item in items:
        if not item and (val := get_val()):
            break
    else:
        return
    # False positive: only reachable through the break.
    print(val)  # [possibly-used-before-assignment]


def use_after_while(flag):
    while flag or (val := get_val()):
        flag = False
    # False positive: the loop only exits when the whole test is false,
    # so the walrus was evaluated.
    print(val)  # [possibly-used-before-assignment]


def match_guard(subject, flag):
    match subject:
        case 1 if flag and (val := get_val()):
            # False positive: the guard is true here, so val is set.
            print(val)  # [possibly-used-before-assignment]
        case 2 if flag or (val2 := get_val()):
            print(val2)  # [possibly-used-before-assignment]


def boolean_stored_in_variable(flag):
    ok = flag and (val := get_val())
    if ok:
        # False positive: ok is only truthy when val is set, but the value
        # of ok is not followed through the variable.
        print(val)  # [possibly-used-before-assignment]
