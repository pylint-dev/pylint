# pylint: disable=missing-docstring,too-few-public-methods,unused-variable
class Y:
    def other(self) -> Y:
        return self


def func():
    class X:
        def other(self) -> X:
            return self
