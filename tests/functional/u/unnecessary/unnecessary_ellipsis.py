"""Emit a warning when the ellipsis constant is used and can be avoided"""

# pylint: disable=missing-docstring, too-few-public-methods, invalid-name, unused-argument, comparison-of-constants, useless-else-on-loop

from typing import TYPE_CHECKING, List, overload, Protocol, Union

# Ellipsis and preceding statement
try:
    A = 2
except ValueError:
    A = 24
    ...  # [unnecessary-ellipsis]

def ellipsis_and_subsequent_statement():
    ...  # [unnecessary-ellipsis]
    return 0

# The parent of ellipsis is an assignment
B = ...
C = [..., 1, 2, 3]

# The parent of ellipsis is a call
if "X" is type(...):
    ...

def docstring_only():
    '''In Python, stubbed functions often have a body that contains just a
    single `...` constant, indicating that the function doesn't do
    anything. However, a stubbed function can also have just a
    docstring, and function with a docstring and no body also does
    nothing.
    '''


# This function has no docstring, so it needs a `...` constant.
def ellipsis_only():
    ...


def docstring_and_ellipsis():
    '''This function doesn't do anything, but it has a docstring, so its
    `...` constant is useless clutter.

    NEW CHECK: unnecessary-ellipsis

    This would check for stubs with both docstrings and `...`
    constants, suggesting the removal of the useless `...`
    constants
    '''
    ... # [unnecessary-ellipsis]


class DocstringOnly:
    '''The same goes for class stubs: docstring, or `...`, but not both.
    '''


# No problem
class EllipsisOnly:
    ...


class DocstringAndEllipsis:
    '''Whoops! Mark this one as bad too.
    '''
    ... # [unnecessary-ellipsis]


# Function overloading
@overload
def summarize(data: int) -> float: ...


@overload
def summarize(data: str) -> str: ...


def summarize(data):
    if isinstance(data, str):
        ...
    return float(data)



# Method overloading
class MyIntegerList(List[int]):
    @overload
    def __getitem__(self, index: int) -> int: ...

    @overload
    def __getitem__(self, index: slice) -> List[int]: ...

    def __getitem__(self, index: Union[int, slice]) -> Union[int, List[int]]:
        if isinstance(index, int):
            ...
        elif isinstance(index, slice):
            ...
        else:
            raise TypeError(...)

# Ellipsis is allowed as a default argument
def func_with_ellipsis_default_arg(a = ...) -> None:
    "Some docstring."

# Ignore if the ellipsis is inside a container:
my_list = [...]
my_tuple = (...,)
my_set = {...}

# Ellipsis inside a container which is a value in a dictionary
mydict1 = {'x': [...]}
mydict2 = {'x': {...}}
mydict3 = {'x': (...,)}

# Ignore if the ellipsis is used with a lambda expression
print("x", lambda: ...)


def func1(val1, _):
    if val1 is not ...:
        pass


def func2(val1, val2):
    """Ignore if ellipsis is used on comparisons.
    See https://github.com/pylint-dev/pylint/issues/6071."""
    if val1 is not ... and val2:
        pass


assert "x" != ...


class ProtocolInterface(Protocol):
    def value(self) -> int:
        """Return a value."""
        ...


class ProtocolWithImplementation(Protocol):
    def value(self) -> int:
        """Return a value."""
        ...  # [unnecessary-ellipsis]
        return 1


class ProtocolWithTypeChecking(Protocol):
    if TYPE_CHECKING:
        def static_only(self) -> int:
            """A static-only protocol method."""
            ...


class ProtocolWithTypeCheckingAndImplementation(Protocol):
    if TYPE_CHECKING:
        def static_only(self) -> int:
            """A static-only protocol method with implementation."""
            ...  # [unnecessary-ellipsis]
            return 1


class NonProtocolWithTypeChecking:
    if TYPE_CHECKING:
        def static_only(self) -> int:
            """A static-only method in normal class."""
            ...  # [unnecessary-ellipsis]


class ProtocolWithNestedCondition(Protocol):
    if TYPE_CHECKING:
        if TYPE_CHECKING:
            def nested_method(self) -> int:
                """A nested protocol method."""
                ...


def alone_in_else(value):
    if value:
        value += 1
        value += 2
    else:
        ...


def after_statement_in_else(value):
    if value:
        value += 1
    else:
        print(value)
        ...  # [unnecessary-ellipsis]


def alone_in_for_else(values):
    for value in values:
        print(value)
        print(value)
    else:
        ...


def alone_in_while_else(value):
    while value:
        value -= 1
        print(value)
    else:
        ...


def alone_in_try_else(value):
    try:
        value += 1
        value += 2
    except ValueError:
        pass
    else:
        ...


def after_statement_in_finally(value):
    try:
        value += 1
    finally:
        print(value)
        ...  # [unnecessary-ellipsis]
