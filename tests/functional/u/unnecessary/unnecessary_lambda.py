# pylint: disable=undefined-variable, use-list-literal, unnecessary-lambda-assignment, use-dict-literal, disallowed-name
"""test suspicious lambda expressions
"""


# Some simple examples of the most commonly encountered forms.
# +1: [unnecessary-lambda]
_ = lambda: list()  # replaceable with "list"
# +1: [unnecessary-lambda]
_ = lambda x: hash(x)  # replaceable with "hash"
# +1: [unnecessary-lambda]
_ = lambda x, y: min(x, y)  # replaceable with "min"

# A function that can take any arguments given to it.
_anyargs = lambda *args, **kwargs: 'completely arbitrary return value'

# Some more complex forms of unnecessary lambda expressions.
# +1: [unnecessary-lambda]
_ = lambda x, /: hash(x)  # replaceable with "hash"
# +1: [unnecessary-lambda]
_ = lambda *args: _anyargs(*args)
# +1: [unnecessary-lambda]
_ = lambda **kwargs: _anyargs(**kwargs)
# +1: [unnecessary-lambda]
_ = lambda *args, **kwargs: _anyargs(*args, **kwargs)
# +1: [unnecessary-lambda]
_ = lambda x, y, z, *args, **kwargs: _anyargs(x, y, z, *args, **kwargs)

# These don't use their parameters in their body
# +1: [unnecessary-lambda]
_ = lambda x: z(lambda x: x)(x)
# +1: [unnecessary-lambda]
_ = lambda x, y: z(lambda x, y: x + y)(x, y)

# Lambdas that are *not* unnecessary and should *not* trigger warnings.
_ = lambda x: x
_ = lambda x: x()
_ = lambda x=4: hash(x)
_ = lambda x, y: list(range(y, x))
_ = lambda x: list(range(5, x))
_ = lambda x, y: list(range(x, 5))
_ = lambda x, y, z: x.y(z)
_ = lambda: 5
_ = lambda **kwargs: _anyargs()
_ = lambda **kwargs: _anyargs(**dict([('three', 3)]))
_ = lambda **kwargs: _anyargs(**{'three': 3})
_ = lambda dict_arg, **kwargs: _anyargs(kwargs, **dict_arg)
_ = lambda *args: _anyargs()
_ = lambda *args: _anyargs(*list([3, 4]))
_ = lambda *args: _anyargs(*[3, 4])
_ = lambda list_arg, *args: _anyargs(args, *list_arg)
_ = lambda: _anyargs(*[3])
_ = lambda: _anyargs(**{'three': 3})
_ = lambda: _anyargs(*[3], **{'three': 3})
_ = lambda: _anyargs(func=42)

# pylint: disable=missing-function-docstring
def f(d):
    print(lambda x: str(x, **d))

# Don't warn about this.
_ = lambda: code().analysis()

_ = lambda **kwargs: dict(bar=42, **kwargs)

# These use the lambda parameters in their body
_ = lambda x: x(x)
_ = lambda x, y: x(x, y)
_ = lambda x: z(lambda y: x + y)(x)


# https://github.com/pylint-dev/pylint/issues/8192

# foo does not yet exist, so replacing lambda x: foo.get(x) with
# foo.get will raise NameError
g = lambda x: foo.get(x)

# an object is created and given the name 'foo'
foo = {1: 2}
assert g(1) == 2

# a new object is created and given the name 'foo'; first object is lost
foo = {1: 3}
assert g(1) == 3

# the name 'foo' is deleted; second object is lost; there is no foo
del foo

assert g(1) == 3  # NameError: name 'foo' is not defined


def test_reassigned_in_func():
    mapping = {"hello": 42}
    callback = lambda k: mapping.get(k)
    assert callback("hello") == 42
    mapping = {"goodbye": 0}
    assert callback("goodbye") == 0


def test_deleted_in_func():
    mapping = {"hello": 42}
    callback = lambda k: mapping.get(k)
    del mapping
    return callback


# Regression test for https://github.com/pylint-dev/pylint/issues/9306
# The lambda defers looking up a name that is only bound further down,
# so it cannot be replaced by the bare name.
class Wrapper:  # pylint: disable=too-few-public-methods
    """Holds a callable."""

    def __init__(self, func):
        self.func = func


DEFERRED = Wrapper(lambda: defined_later())


def defined_later():
    return "later"


# A recursive definition: without the lambda, the name is not defined yet.
NESTED = {"leaf": str, "node": lambda x: NESTED["leaf"](x)}
ANNOTATED_NESTED: dict = {"leaf": str, "node": lambda x: ANNOTATED_NESTED["leaf"](x)}
# +1: [unnecessary-lambda]
NOT_RECURSIVE: dict = {"node": lambda x: NESTED["leaf"](x)}


class ClassBody:  # pylint: disable=too-few-public-methods
    """The lambda uses the global name, it can't see the one from the class body."""

    # +1: [unnecessary-lambda]
    defined_later = Wrapper(lambda: defined_later())


class Parent:
    """Rebinds some of its attributes after the instance is created."""

    def __init__(self, connect, register):
        self.connect = connect
        self.unsubscribe = connect()
        self.stop = connect()
        register(lambda: self.unsubscribe())
        register(lambda: self.stop())
        self.stop = connect()
        # +1: [unnecessary-lambda]
        register(lambda: self.connect())
        # +1: [unnecessary-lambda]
        register(lambda: self.reconnect())

    def reconnect(self):
        self.unsubscribe()
        self.unsubscribe = self.connect()

    def register_later(self, register):
        register(lambda: self.unsubscribe())
        register(lambda: self.unsubscribe.cancel())
        # +1: [unnecessary-lambda]
        register(lambda: self.connect())


class Child(Parent):
    """The attribute is rebound in the parent class."""

    def register_in_child(self, register):
        register(lambda: self.unsubscribe())
