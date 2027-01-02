"""A super() call whose first argument is a PEP 695 TypeVar must not crash no-member."""
# pylint: disable=missing-docstring,no-method-argument,expression-not-assigned,too-few-public-methods,bad-super-call

type Alias[T] = int


class C:
    def f():
        super(T, int).a  # [undefined-variable]
