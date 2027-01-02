# pylint: disable=missing-docstring, broad-exception-raised, too-few-public-methods, redefined-outer-name
# pylint: disable=consider-using-sys-exit, protected-access, using-constant-test, unnecessary-comprehension

import os
import signal
import sys
from typing import NoReturn

def func1():
    return 1
    print('unreachable') # [unreachable]

def func2():
    while 1:
        break
        print('unreachable') # [unreachable]

def func3():
    for i in (1, 2, 3):
        print(i)
        continue
        print('unreachable') # [unreachable]

def func4():
    raise Exception
    return 1 / 0 # [unreachable]


# https://github.com/pylint-dev/pylint/issues/4698
def func5():
    """Empty generator functions should be allowed."""
    return
    yield

def func6():
    """Add 'unreachable' if yield is followed by another node."""
    return
    yield
    print("unreachable")  # [unreachable]

def func7():
    sys.exit(1)
    var = 2 + 2  # [unreachable]
    print(var)

def func8():
    signal.signal(signal.SIGTERM, lambda *args: sys.exit(0))
    try:
        print(1)
    except KeyboardInterrupt:
        pass


def func8_compound_lambda():
    """Terminating call in compound lambda expr shouldn't mark next stmt unreachable (#8567)."""
    signal.signal(
        signal.SIGINT,
        lambda sig, frame: [print("Aborted using CTRL+C"), sys.exit(1)],
    )
    print("Signal handler installed.")


def func8_default_of_lambda_in_lambda_body():
    """The inner lambda's default only runs when the outer lambda is called."""
    signal.signal(signal.SIGINT, lambda sig, frame: (lambda x=sys.exit(1): x))
    print("Signal handler installed.")


class FalseExit:
    def exit(self, number):
        print(f"False positive this is not sys.exit({number})")

def func_false_exit():
    sys  = FalseExit()
    sys.exit(1)
    var = 2 + 2
    print(var)

def func9():
    os._exit()
    var = 2 + 2  # [unreachable]
    print(var)

def func10():
    exit()
    var = 2 + 2  # [unreachable]
    print(var)

def func11():
    quit()
    var = 2 + 2  # [unreachable]
    print(var)

incognito_function = sys.exit  # pylint: disable=invalid-name
def func12():
    incognito_function()
    var = 2 + 2  # [unreachable]
    print(var)

def func13():
    def inner() -> NoReturn:
        while True:
            pass

    inner()
    print("unreachable")  # [unreachable]

async def func14():
    async def inner() -> NoReturn:
        while True:
            pass

    await inner()
    print("unreachable")  # [unreachable]

async def func15():
    async def inner() -> NoReturn:
        while True:
            pass

    coro = inner()
    print("reachable")
    await coro


def func_quitter_instantiation():
    """Instantiating ``_sitebuiltins.Quitter`` does not exit, only calling it does."""
    import _sitebuiltins  # pylint: disable=import-outside-toplevel

    quitter = _sitebuiltins.Quitter("exit", "")
    print(quitter)
    quitter()
    print("unreachable")  # [unreachable]


# https://github.com/pylint-dev/pylint/issues/8909
def raising_generator():
    """The yield makes the exception occur on iteration, rather than on calling."""
    raise ValueError("failure")
    yield


async def raising_async_generator():
    """The same applies to async generators."""
    raise ValueError("failure")
    yield


def raising_generator_with_value():
    raise ValueError("failure")
    yield 1


def reraising_generator():
    try:
        raise ValueError("failure")
    except ValueError:  # pylint: disable=try-except-raise
        raise
        yield


def raising_generator_with_unreachable_statement():
    raise ValueError("failure")
    yield
    print("unreachable")  # [unreachable]


def raising_generator_with_yield_from():
    raise ValueError("failure")
    yield from ()


def exiting_generator():
    """sys.exit() raises SystemExit, so it only exits on iteration too."""
    sys.exit(1)
    yield


def terminating_call_in_generator_expression_element(items):
    """The element of a generator expression only runs on iteration."""
    _ = (sys.exit(item) for item in items)
    print("Still reachable.")


def terminating_call_in_generator_expression_condition(items):
    """The conditions of a generator expression only run on iteration."""
    _ = (item for item in items if sys.exit(item))
    print("Still reachable.")


def terminating_call_in_generator_expression_second_iterable(items):
    """Only the first iterable of a generator expression runs on creation."""
    _ = (other for item in items for other in sys.exit(item))
    print("Still reachable.")


def terminating_call_in_generator_expression_consumed_by_next(items):
    """Known false negative, on purpose.

    ``next(checks)`` either exits or raises ``StopIteration``, so the last
    ``print`` never runs. Seeing it would mean inferring what every
    ``next()``, ``list()`` or ``for`` loop consumes, on every call, for a
    generator expression that only exists to stop the program: a pattern
    that hardly ever happens in real code. Not worth the cost.
    """
    checks = (sys.exit(item) for item in items)
    next(checks)
    print("Never runs, but not reported.")


def terminating_call_in_conditional_expression(condition):
    """Only one branch of a conditional expression runs."""
    _ = sys.exit(1) if condition else 2
    print("Still reachable.")
    _ = 2 if condition else sys.exit(1)
    print("Still reachable too.")


def terminating_call_in_always_taken_branch():
    """A constant condition always selects the terminating branch."""
    _ = sys.exit(1) if True else 2
    print("Unreachable.")  # [unreachable]


def terminating_call_in_never_taken_branch():
    """A constant condition never selects the terminating branch."""
    _ = 2 if True else sys.exit(1)
    print("Still reachable.")
    _ = sys.exit(1) if False else 2
    print("Still reachable too.")
    _ = 2 if False else sys.exit(1)
    print("Unreachable.")  # [unreachable]


def terminating_call_behind_short_circuit(condition):
    """Short-circuit operators may skip the terminating call."""
    _ = condition and sys.exit(1)
    print("Still reachable.")
    _ = condition or sys.exit(1)
    print("Still reachable too.")


def terminating_call_after_constant_short_circuit():
    """Constant operands that do not short-circuit always reach the call."""
    _ = True and sys.exit(1)
    print("Unreachable.")  # [unreachable]


def terminating_call_after_constant_or():
    _ = False or sys.exit(1)
    print("Unreachable.")  # [unreachable]


def terminating_call_before_short_circuit(condition):
    """The first operand of a short-circuit operator always runs."""
    _ = sys.exit(1) or condition
    print("Unreachable.")  # [unreachable]


def terminating_call_in_comprehension_element(items):
    """A comprehension element does not run for an empty iterable."""
    _ = [sys.exit(item) for item in items]
    print("Still reachable.")
    _ = {sys.exit(item) for item in items}
    print("Still reachable too.")
    _ = {item: sys.exit(item) for item in items}
    print("Still reachable as well.")


def terminating_call_in_comprehension_condition(items):
    _ = [item for item in items if sys.exit(item)]
    print("Still reachable.")


def terminating_call_in_comprehension_second_iterable(items):
    _ = [other for item in items for other in sys.exit(item)]
    print("Still reachable.")


def terminating_call_in_comprehension_first_iterable():
    """The iterable of the first ``for`` always runs."""
    _ = [item for item in sys.exit(1)]
    print("Unreachable.")  # [unreachable]


def terminating_call_in_chained_comparison(first, second):
    """Later operands of a chained comparison may be skipped."""
    _ = first < second < sys.exit(1)
    print("Still reachable.")


def terminating_call_in_assert_message(condition):
    """The message of an ``assert`` only runs when the test fails."""
    assert condition, sys.exit(1)
    print("Still reachable.")


def terminating_call_as_first_comparator(first, second):
    """The first comparator of a chained comparison always runs."""
    _ = first < sys.exit(1) < second
    print("Unreachable.")  # [unreachable]


def terminating_call_in_assert_test():
    """The test of an ``assert`` always runs."""
    assert sys.exit(1)
    print("Unreachable.")  # [unreachable]


def terminating_call_in_both_branches(condition):
    """Every path through the conditional expression terminates."""
    _ = sys.exit(1) if condition else os._exit(2)
    print("Unreachable.")  # [unreachable]


def terminating_call_in_both_nested_branches(condition, other):
    _ = sys.exit(1) if condition else (os._exit(2) if other else sys.exit(3))
    print("Unreachable.")  # [unreachable]


def terminating_call_in_one_nested_branch(condition, other):
    _ = sys.exit(1) if condition else (os._exit(2) if other else 3)
    print("Still reachable.")


def terminating_call_on_every_short_circuit_path(condition):
    """``condition and sys.exit(1)`` is false whenever it completes."""
    _ = condition and sys.exit(1) or sys.exit(2)
    print("Unreachable.")  # [unreachable]


def terminating_call_on_every_short_circuit_path_and(condition):
    """``condition or sys.exit(1)`` is true whenever it completes."""
    _ = (condition or sys.exit(1)) and sys.exit(2)
    print("Unreachable.")  # [unreachable]


def terminating_call_on_some_short_circuit_paths(condition, other):
    _ = condition and other or sys.exit(1)
    print("Still reachable.")
    _ = (condition and sys.exit(1)) and sys.exit(2)
    print("Still reachable too.")


def terminating_calls_in_both_operands():
    """The first call terminates, the next statement is reported once."""
    _ = sys.exit(1) or sys.exit(2)
    print("Unreachable.")  # [unreachable]


def terminating_call_in_lambda_default():
    """The default value of a lambda runs when the lambda is created."""
    _ = [lambda value=sys.exit(1): value]
    print("Unreachable.")  # [unreachable]


def terminating_call_in_generator_expression_first_iterable():
    """The first iterable of a generator expression runs on creation."""
    _ = (item for item in sys.exit(1))
    print("Unreachable.")  # [unreachable]


def terminating_call_in_match_case_guard(value):
    """A case guard only runs when the pattern of its case matches."""
    match value:
        case 1 if sys.exit(1):
            pass
        case _:
            pass
    print("Still reachable.")
