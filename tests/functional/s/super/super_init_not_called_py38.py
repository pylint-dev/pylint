"""Tests for super-init-not-called with Protocol."""
# pylint: disable=too-few-public-methods

from abc import abstractmethod
from typing import Protocol


class MyProtocol(Protocol):
    """A protocol."""

    @abstractmethod
    def __init__(self) -> None:
        raise NotImplementedError


class ProtocolImplimentation(MyProtocol):
    """An implementation."""

    def __init__(self) -> None:
        ...


# typing sets a placeholder __init__ on the protocols that do not define one
# https://github.com/pylint-dev/pylint/issues/9225
class ProtocolWithoutInit(Protocol):
    """A protocol without __init__."""


class ImplementationWithoutInit(ProtocolWithoutInit):
    """An implementation without __init__."""


class ChildOfImplementationWithoutInit(ImplementationWithoutInit):
    """There is no parent __init__ to call."""

    def __init__(self) -> None:
        ...


class ParentWithInit:
    """A parent with an __init__."""

    def __init__(self) -> None:
        ...


class ChildWithTwoParents(ImplementationWithoutInit, ParentWithInit):
    """The __init__ of the second parent should still be called."""

    def __init__(self) -> None:  # [super-init-not-called]
        ...


class ImplementationWithRealInit(ProtocolWithoutInit, ParentWithInit):
    """The placeholder of the protocol runs ParentWithInit.__init__."""


class ChildOfImplementationWithRealInit(ImplementationWithRealInit):
    """The __init__ behind the placeholder should be called."""

    def __init__(self) -> None:  # [super-init-not-called]
        ...


class ChildCallingRealInit(ImplementationWithRealInit, ParentWithInit):
    """The __init__ behind the placeholder is called directly."""

    def __init__(self) -> None:
        ParentWithInit.__init__(self)


class ProtocolWithInit(Protocol):
    """A protocol with an __init__."""

    def __init__(self) -> None:
        print(self)


class ImplementationInheritingInit(ProtocolWithInit):
    """An implementation that inherits the __init__ of its protocol."""


class ChildOfImplementationInheritingInit(ImplementationInheritingInit):
    """The inherited __init__ should be called."""

    def __init__(self) -> None:  # [super-init-not-called]
        ...


class ChildOfProtocolAndParentWithInit(ProtocolWithoutInit, ParentWithInit):
    """Known false negative: a direct protocol parent hides the next parents."""

    def __init__(self) -> None:
        ...
