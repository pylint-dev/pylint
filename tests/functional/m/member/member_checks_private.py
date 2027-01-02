"""Private names are mangled, so they can't be read as written outside of their class."""
# pylint: disable=missing-class-docstring,missing-function-docstring,protected-access
# pylint: disable=too-few-public-methods,unused-private-member
# pylint: disable=attribute-defined-outside-init,pointless-statement


class Foo:
    __class_value = 42

    def __init__(self):
        self.__instance_value = 1

    def __method(self):
        return self.__instance_value

    def same_class(self, other):
        def nested():
            return Foo.__class_value

        return nested() + Foo().__instance_value + other.__method()


class Child(Foo):
    pass


print(Foo.__class_value)  # [no-member]
print(Foo().__instance_value)  # [no-member]
print(Foo().__method())  # [no-member]
print(Child.__class_value)  # [no-member]
print(Foo._Foo__class_value, Foo()._Foo__instance_value, Foo.__name__)


def in_function():
    return Foo.__class_value  # [no-member]


class Other:
    def use(self):
        return Foo.__class_value  # [no-member]


class _Foo:
    """Leading underscores are stripped, so this mangles like ``Foo``."""

    def use(self):
        return Foo.__class_value


class __:  # pylint: disable=invalid-name
    """Names are not mangled in a class named only with underscores."""

    __value = 1


print(__.__value)

# Names set outside of a class are not mangled.
external = Foo()
external.__external = 0
print(external.__external)


def func():
    pass


func.__external = 0
print(func.__external)


class Factory:
    def build(self):
        # The keys of the namespace are strings: they are not mangled.
        return type("Built", (), {"__value": 1})


print(Factory().build().__value)

try:
    Foo.__class_value
except AttributeError:
    pass
