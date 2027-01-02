# pylint: disable=missing-docstring, invalid-name, too-few-public-methods


def some_func():
    pass


def decorate(func):
    """Decorate *fn* to return ``self`` to enable chained method calls."""
    def wrapper(self, *args, **kw):
        func(self, *args, **kw)
        return 42
    return wrapper


class Class:

    def some_method(self):
        pass

    @decorate
    def some_other_decorated_method(self):
        pass

    def some_other_method(self):
        value = self.some_method()  # [assignment-from-no-return]
        other_value = self.some_other_decorated_method()
        return value + other_value


VALUE = some_func() # [assignment-from-no-return]
FUNCTIONS = [some_func]
VALUE_FROM_SUBSCRIPT = FUNCTIONS[0]()  # [assignment-from-no-return]


class Parent:
    """Parent class"""

    def compute(self):
        """This isn't supported by all child classes"""

        raise ValueError('Not supported for this object')

    def test(self):
        """Test"""

        result = self.compute()
        return result


class Child(Parent):
    """Child class"""

    def compute(self):
        """This is supported for this child class"""

        return 42


# Regression test for https://github.com/pylint-dev/pylint/issues/4220
class A:
    """Parent class"""
    def f(self):
        """This returns something"""
        return 42


class B(A):
    """Child class"""
    def __init__(self):
        self.a = A()
        result = self.a.f()  # no error here
        print(result)

    def f(self):
        """This doesn't return anything"""


res = B().a.f()  # no error here


# Regression test for https://github.com/pylint-dev/pylint/issues/11114
# A function whose body ends in an unconditional raise never returns normally,
# even when other statements precede the raise (e.g. pathlib.Path.readlink()
# on platforms without symlink support).
class Unsupported:
    """Class with a method that always raises"""

    def readlink(self):
        """Always raises, so assigning its result is not an error"""
        message = f"{type(self).__name__}.readlink() is unsupported"
        raise OSError(message)


link = Unsupported().readlink()  # no error here


# A trailing raise does not make the function no-return if an earlier branch
# can still return: here the bare return yields None, which is still reported.
def early_return_then_raise(value):
    """Returns on one branch, otherwise raises"""
    if value:
        return
    raise ValueError(value)


maybe = early_return_then_raise(None)  # [assignment-from-none]


def choose_function(flag, first, second):
    if flag:
        return first
    return second


def return_none():
    return None  # pylint: disable=useless-return


def return_value():
    return 42


def conditional_calls(flag, unknown):
    callback = choose_function(flag, return_none, some_func)
    mixed_diagnostics = callback()
    callback = choose_function(flag, return_none, return_value)
    possible_value = callback()
    callback = choose_function(flag, some_func, unknown)
    unknown_value = callback()
    return mixed_diagnostics, possible_value, unknown_value


def both_no_return(flag):
    callback = choose_function(flag, some_func, Class().some_method)
    value = callback()  # [assignment-from-no-return]
    return value
