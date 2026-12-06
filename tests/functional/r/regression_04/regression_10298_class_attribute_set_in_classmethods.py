"""Regression test for https://github.com/pylint-dev/pylint/issues/10298

A class attribute that is only assigned through the class, to None in one
classmethod and to a list in another, can be iterated when a method returns it.
Fixed in astroid by pylint-dev/astroid#3351.
"""

# pylint: disable=missing-docstring,invalid-name


class MyClass:
    @classmethod
    def setUpClass(cls):
        MyClass.x = None

    @classmethod
    def fill(cls):
        MyClass.x = [1]

    def value(self) -> list[int]:
        if MyClass.x is None:
            MyClass.fill()
        return MyClass.x


for i in MyClass().value():
    print(i)
