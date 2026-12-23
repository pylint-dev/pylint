# Test for https://github.com/pylint-dev/pylint/issues/6737
# pylint: disable=consider-alternative-union-syntax, deprecated-typing-alias
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import (
    Annotated,
    ClassVar,
    Generic,
    List,
    Literal,
    Optional,
    TypeVar,
    Union,
)

T = TypeVar("T")


class A:
    class Inner:
        pass


class B:
    pass


class Box(Generic[T]):
    pass


class AnnotationOnly:
    optional: Optional[A]
    alternative_optional: A | None
    typing_list: List[A]
    builtin_dict: dict[str, A]
    union: Union[A, B]
    alternative_union: A | B
    nested: dict[str, list[A | None]]
    attribute: list[A.Inner]  # ``Inner`` only, not ``A``
    generic: Box[A]  # ``Box`` and its content
    class_var: ClassVar[A]
    class_object: type[A]
    type_variable: list[T]
    annotated: Annotated[A, B]  # ``A`` only, the rest is metadata
    returned: Callable[[A], B]  # ``B`` only, a callable does not hold its arguments
    unrelated: dict[str, int | None]
    literal: Literal["A"]
    low, high = 0, 1  # not annotated


@dataclass
class ClassLevelDefault:
    optional: A | None = None
    items: list[A] = field(default_factory=list)


class Parameter:
    def __init__(self, optional: A | None, nested: dict[str, list[A]]):
        self.optional = optional
        self.nested = nested


class InstanceDefault:
    def __init__(self):
        self.optional: A | None = None
        self.nested: dict[str, list[A]] = {}


class DeclaredThenAssigned:
    created: A | None  # composition, because of the assignment
    received: list[A]  # aggregation, because of the assignment
    other: list[A]  # does not hide ``received``

    def __init__(self, received: list[A]):
        self.created = A()
        self.received = received
