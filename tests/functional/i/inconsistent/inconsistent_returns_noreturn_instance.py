"""Calling an instance whose ``__call__`` never returns should terminate a branch.

``pytest.xfail`` is such an instance.
https://github.com/pylint-dev/pylint/issues/9674
"""
# pylint: disable=missing-docstring, too-few-public-methods

from typing import NoReturn, overload


class Skip:
    def __call__(self, reason) -> NoReturn:
        raise SystemExit(reason)


class InheritedSkip(Skip):
    pass


class Log:
    def __call__(self, reason) -> None:
        print(reason)


class Exit:
    @overload
    def __call__(self, code: int) -> NoReturn: ...

    @overload
    def __call__(self, code: None) -> None: ...

    def __call__(self, code):
        if code is not None:
            raise SystemExit(code)


skip = Skip()
inherited_skip = InheritedSkip()
log = Log()
leave = Exit()
not_callable = object()


def after_the_call():
    skip("done")
    print("unreachable")  # [unreachable]


def after_the_inherited_call():
    inherited_skip("done")
    print("unreachable")  # [unreachable]


def after_calls_that_return():
    log("done")
    leave(None)
    not_callable()  # [not-callable]
    Skip()
    print("reachable")


def print_platform_specific_command(is_linux):
    if is_linux:
        cmd = "ls"
    else:
        skip("only runs on Linux")
    print(cmd)


def print_possibly_undefined_command(is_linux):
    if is_linux:
        cmd = "ls"
    else:
        log("only runs on Linux")
    print(cmd)  # [possibly-used-before-assignment]


def returns_or_terminates(value):
    if value:
        return value
    skip("no value")


def returns_or_not(value):  # [inconsistent-return-statements]
    if value:
        return value
    log("no value")
