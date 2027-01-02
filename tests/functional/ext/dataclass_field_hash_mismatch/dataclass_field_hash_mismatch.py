"""Tests for dataclass-field-hash-mismatch."""

# pylint: disable=missing-class-docstring, missing-function-docstring
# pylint: disable=invalid-name

import dataclasses
import typing
from dataclasses import InitVar, dataclass, field
from typing import ClassVar


def deco(cls):
    return cls


def custom_field(**kwargs):
    return kwargs


mapping: dict[str, int] = {}
FLAG = False


@dataclass(frozen=True)
class Frozen:
    x: int
    label: str = field(compare=False, hash=True)  # [dataclass-field-hash-mismatch]


@dataclass(unsafe_hash=True)
class UnsafeHash:
    x: int
    label: str = field(compare=False, hash=True)  # [dataclass-field-hash-mismatch]


@deco
@dataclass(frozen=True)
class Decorated:
    x: int
    label: str = field(compare=False, hash=True)  # [dataclass-field-hash-mismatch]


@dataclass
class Plain:
    x: int
    label: str = field(compare=False, hash=True)


@dataclass(frozen=True)
class CompareOnly:
    x: int
    label: str = field(compare=False)


@dataclass(frozen=True)
class HashOnly:
    x: int
    label: str = field(hash=True)


@dataclass(frozen=True, eq=False)
class NoEq:
    x: int
    label: str = field(compare=False, hash=True)


@dataclass(frozen=True)
class NotAField:
    x: int
    label: str = "plain"


@dataclass(frozen=True)
class ClassVarField:
    x: int
    label: ClassVar[str] = field(compare=False, hash=True)


@dataclass(frozen=True)
class InitVarField:
    x: int
    label: InitVar[str] = field(compare=False, hash=True)


@dataclass(frozen=True)
class QualifiedClassVar:
    x: int
    label: typing.ClassVar[str] = field(compare=False, hash=True)


@dataclass(frozen=True)
class QualifiedInitVar:
    x: int
    label: dataclasses.InitVar[str] = field(compare=False, hash=True)


@dataclass(frozen=True)
class StringAnnotation:
    x: int
    label: "typing.ClassVar[str]" = field(compare=False, hash=True)


@dataclass(frozen=True)
class SkippedStatements:
    x: int
    plain = 1
    mapping["x"]: int = 1


@dataclass(frozen=True)
class CustomField:
    x: int
    label: str = custom_field(compare=False, hash=True)


@dataclass(frozen=True)
class UndecidableValues:
    x: int
    flag: int = field(compare=FLAG, hash=True)
    zero: int = field(compare=0, hash=1)


@dataclass(frozen=True)
class UnionAnnotation:
    x: int
    label: int | None = field(compare=False)
