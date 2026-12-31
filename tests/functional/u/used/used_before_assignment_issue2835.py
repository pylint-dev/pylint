"""Extend possibly-used-before-assignment to definitions in try used after try/except.
See https://github.com/pylint-dev/pylint/issues/2835"""
# pylint: disable=missing-function-docstring


def try_except_pass():
    try:
        result = 1 / 0
    except ZeroDivisionError:
        pass
    print(result)  # [possibly-used-before-assignment]


def try_multiple_except_one_missing(val):
    try:
        result = int(val)
    except ValueError:
        result = 0
    except TypeError:
        pass
    print(result)  # [possibly-used-before-assignment]


def try_except_else_only(val):
    try:
        int(val)
    except ValueError:
        pass
    else:
        result = 1
    print(result)  # [possibly-used-before-assignment]


def nested_try_inner_falls_through(val):
    try:
        try:
            result = int(val)
        except ValueError:
            pass
    except TypeError:
        result = 0
    print(result)  # [possibly-used-before-assignment]


def nested_try_outer_falls_through(val):
    try:
        try:
            result = int(val)
        except ValueError:
            result = 0
    except TypeError:
        pass
    print(result)  # [possibly-used-before-assignment]


def try_except_break_used_after_loop(items):
    for item in items:
        try:
            result = int(item)
        except ValueError:
            break
    print(result)  # [possibly-used-before-assignment]


def try_except_inner_loop_break(items):
    for item in items:
        try:
            result = int(item)
        except ValueError:
            for _ in items:
                break
        print(result)  # [possibly-used-before-assignment]


def try_finally_no_except(val):
    try:
        result = int(val)
    finally:
        pass
    print(result)


def try_except_all_handlers_safe(val):
    try:
        result = int(val)
    except ValueError:
        result = 0
    except TypeError:
        return
    except KeyError as exc:
        raise RuntimeError from exc
    print(result)


def defined_before_try(val):
    result = None
    try:
        result = int(val)
    except ValueError:
        pass
    print(result)


def defined_in_finally(val):
    try:
        result = int(val)
    except ValueError:
        pass
    finally:
        result = 0
    print(result)


def defined_in_try_used_in_else(val):
    try:
        result = int(val)
    except ValueError:
        pass
    else:
        print(result)


def try_except_continue_or_break_in_loop(items):
    for item in items:
        try:
            result = int(item)
        except ValueError:
            continue
        except TypeError:
            break
        print(result)


def used_before_try_except(val):
    print(result)  # [used-before-assignment]
    try:
        result = int(val)
    except ValueError:
        pass


def func_defined_in_try():
    try:
        def helper():
            return 1
    except ValueError:
        pass
    helper()  # [possibly-used-before-assignment]
