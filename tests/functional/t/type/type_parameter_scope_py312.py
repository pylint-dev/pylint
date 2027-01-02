"""PEP 695 type parameters have their own scope, around the one of their owner."""
# pylint: disable=missing-docstring,too-few-public-methods,unused-argument,invalid-name

import os  # [unused-import]


# The type parameter hides the name of the module in all the signature and the body
def hide_import[os](arg1: os) -> os:
    return arg1


def hide_defined_later[Later](arg1: Later) -> Later:
    return arg1


Later = 1


# Bounds are lazily evaluated, in the scope that contains the owner
class BoundDefinedLater[T: DefinedLater]:
    attr: T


def bound_defined_later[T: DefinedLater](arg1: T) -> T:
    return arg1


class DefinedLater: ...


class BoundIsItself[T: BoundIsItself]:
    attr: T


class BoundInOwnBody[T: Member]:  # [undefined-variable]
    Member = int


class Parent:
    Member = int

    def method[T: Member](self, arg1: T) -> T:
        return arg1

    class Child[T: Member]:
        attr: T

    type Alias[T] = Member | T
    type AliasOfItself = Parent | None


def sibling[T, S: T](arg1: S) -> S:
    return arg1


# Visible in the bases and in the nested scopes
class Generic[T](list[T]):
    def method(self, arg1: T) -> T:
        def nested[S](arg2: S, arg3: T) -> S:
            print(arg3)
            return arg2

        return nested(arg1, arg1)


# Not visible in the decorators and in the defaults of the arguments
def default[T](arg1=T):  # [undefined-variable, unused-variable]
    return arg1


def keyword_default[T](arg1: T, *, arg2, arg3=(T,)) -> T:  # [undefined-variable]
    return arg1


@T  # [undefined-variable]
def decorated[T](arg1: T) -> T:
    return arg1


@T  # [undefined-variable]
class Decorated[T]:
    attr: T


# Not visible after the owner
type Pair[A, B] = tuple[A, B]


def hide_nothing(A):
    return A


print(B)  # [undefined-variable]


def unused[T]():  # [unused-variable]
    return 1


def hide_builtin[id](arg1: id) -> id:  # [redefined-builtin]
    return arg1


# An alias without type parameters can use the class around it
# https://github.com/pylint-dev/astroid/pull/3119
class Basket:
    class Fruit: ...

    type Itself = Basket
    type FromItself = Basket.Fruit
