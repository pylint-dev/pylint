"""Names in the keyword arguments of a class definition are evaluated in the scope
that defines the class, like the bases.

https://github.com/pylint-dev/pylint/issues/5794
"""
# pylint: disable=too-few-public-methods,missing-class-docstring
# pylint: disable=missing-function-docstring,unused-variable


class Base:
    def __init_subclass__(cls, **kwargs):
        pass


class Outer:
    TAG = 0x50

    class Label(Base, tag=TAG):
        pass

    class Template(Base, nested=[Label]):
        # The body of a nested class does not see the enclosing class body.
        labels = [Label]  # [undefined-variable]

    class Shadow(Base, nested=[Label]):
        Label = None

    class Early(Base, nested=Later):  # [used-before-assignment]
        pass

    class Later(Base):
        pass

    # The class body is not visible from the body of a lambda.
    class Lazy(Base, factory=lambda: Label):  # [undefined-variable]
        pass

    # The class body is not visible from a method.
    def method(self):
        class Inner(Base, tag=TAG):  # [undefined-variable]
            pass
