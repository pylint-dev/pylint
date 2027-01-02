"""If the else block returns, it is generally safe to rely on assignments in the except."""
# pylint: disable=missing-function-docstring, invalid-name, useless-return
import sys
from contextlib import suppress

def valid():
    """https://github.com/pylint-dev/pylint/issues/6790"""
    try:
        pass
    except ValueError:
        error = True
    else:
        return

    print(error)


def invalid():
    """The finally will execute before the else returns."""
    try:
        pass
    except ValueError:
        error = None
    else:
        return
    finally:
        print(error)  # [used-before-assignment]


def invalid_2():
    """The else does not return in every branch."""
    try:
        pass
    except ValueError:
        error = None
    else:
        if range(0):
            return
    finally:
        print(error)  # [used-before-assignment]


def invalid_3():
    """Not every except defines the name."""
    try:
        pass
    except ValueError:
        error = None
    except KeyError:
        pass
    finally:
        print(error)  # [used-before-assignment]


def invalid_4():
    """Should not rely on the name in the else even if it returns."""
    try:
        pass
    except ValueError:
        error = True
    else:
        print(error)  # [used-before-assignment]
        return

def valid_exit():
    try:
        pass
    except SystemExit as e:
        lint_result = e.code
    else:
        sys.exit("Bad")
    if lint_result != 0:
        sys.exit("Error is 0.")

    print(lint_result)


def valid_else_raises(func):
    """The name is always defined when the else raises."""
    try:
        func()
    except ValueError as exc:
        error = exc
    else:
        raise AssertionError("ValueError expected")
    return error


def valid_try_raises(func):
    """The end of the try is never reached, so an except has to run."""
    try:
        func()
        raise AssertionError("ValueError expected")
    except ValueError as exc:
        error = exc
    return error


def valid_try_exits(func):
    """Same as above with a call that never returns."""
    try:
        func()
        sys.exit(0)
    except ValueError as exc:
        error = exc
    return error


def invalid_else_raises_handler_passes(func):
    """Not every except defines the name."""
    try:
        func()
    except ValueError as exc:
        error = exc
    except KeyError:
        pass
    else:
        raise AssertionError("ValueError expected")
    return error  # [used-before-assignment]


def invalid_else_raises_used_in_finally(func):
    """The finally runs before the exception of the else propagates."""
    try:
        func()
    except ValueError as exc:
        error = exc
    else:
        raise AssertionError("ValueError expected")
    finally:
        print(error)  # [used-before-assignment]


def invalid_else_raises_in_one_branch(func):
    """The else does not raise in every branch."""
    try:
        result = func()
    except ValueError as exc:
        error = exc
    else:
        if result:
            raise AssertionError("ValueError expected")
    return error  # [used-before-assignment]


def valid_else_raises_inside_outer_try(func):
    """The outer except is skipped when the name is used."""
    try:
        try:
            func()
        except ValueError as exc:
            error = exc
        else:
            raise AssertionError("ValueError expected")
        print(error)
    except AssertionError:
        pass


def invalid_else_raises_caught_by_outer_try(func):
    """The outer except catches the exception of the else."""
    try:
        try:
            func()
        except ValueError as exc:
            error = exc
        else:
            raise AssertionError("ValueError expected")
    except AssertionError:
        pass
    return error  # [used-before-assignment]


def invalid_else_raises_used_in_outer_except(func):
    """Same as above with the usage in the outer except."""
    try:
        try:
            func()
        except ValueError as exc:
            error = exc
        else:
            raise AssertionError("ValueError expected")
    except AssertionError:
        print(error)  # [used-before-assignment]


def invalid_break_before_raise(func):
    """The break leaves the loop without an exception."""
    for _ in range(3):
        try:
            if func():
                break
            raise ValueError("retry")
        except ValueError as exc:
            error = exc
    print(error)  # [used-before-assignment]


def invalid_try_raises_used_in_nested_finally(func, verbose):
    """The finally also runs when no except matches."""
    try:
        func()
        raise ValueError("always")
    except ValueError as exc:
        error = exc
    finally:
        if verbose:
            print(error)  # [used-before-assignment]


def invalid_try_raises_used_in_other_except(func):
    """Only one except runs."""
    try:
        func()
        raise ValueError("always")
    except KeyError as exc:
        error = exc
    except ValueError:
        print(error)  # [used-before-assignment]
        raise


def invalid_else_raises_suppressed(func):
    """The context manager catches the exception of the else."""
    with suppress(AssertionError):
        try:
            func()
        except ValueError as exc:
            error = exc
        else:
            raise AssertionError("ValueError expected")
    return error  # [used-before-assignment]


def invalid_try_exits_caught(func):
    """The outer except catches the exit."""
    try:
        try:
            func()
            sys.exit(0)
        except ValueError as exc:
            error = exc
    except SystemExit:
        pass
    return error  # [used-before-assignment]
