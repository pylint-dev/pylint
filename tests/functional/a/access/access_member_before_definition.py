# pylint: disable=missing-docstring,too-few-public-methods,invalid-name
# pylint: disable=attribute-defined-outside-init


class Aaaa:
    """class with attributes defined in wrong order"""

    def __init__(self):
        var1 = self._var2  # [access-member-before-definition]
        self._var2 = 3
        self._var3 = var1


class Bbbb:
    A = 23
    B = A

    def __getattr__(self, attr):
        try:
            return self.__repo
        except AttributeError:
            self.__repo = attr
            return attr

    def catchme(self, attr):
        """no AttributeError caught"""
        try:
            return self._repo  # [access-member-before-definition]
        except ValueError:
            self._repo = attr
            return attr


class Mixin:
    def test_mixin(self):
        """Don't emit access-member-before-definition for mixin classes."""
        if self.already_defined:
            # pylint: disable=attribute-defined-outside-init
            self.already_defined = None


# Test for regression in bitbucket issue 164
# https://bitbucket.org/logilab/pylint/issue/164/
class MyClass1:
    def __init__(self):
        self.first += 5  # [access-member-before-definition]
        self.first = 0


class BareAnnotationNotADefinition:
    def process(self):
        _ = self.widget  # known false negative
        self.widget: int


class AnnotatedAssignmentIsADefinition:
    def process(self):
        _ = self.widget  # [access-member-before-definition]
        self.widget: int = 5


class AccessInCalledMethod:
    def __init__(self, other):
        str()
        other.use_later()

        def nested():
            self.use_later()

        self.use_later()  # [access-member-before-definition]
        self.later = 1
        nested()

    def use_later(self):
        return self.later + self.later


class DefinedBeforeCalledMethod:
    def __init__(self):
        self.defined = 1
        self.use_defined()

    def use_defined(self):
        return self.defined


class AccessInLambda:
    def __init__(self):
        self.callback = lambda: self.later
        self.later = 1


class MethodReferenceIsNotCalled:
    def __init__(self):
        _ = self.use_later
        self.later = 1

    def use_later(self):
        return self.later


class StreamBase:
    def body(self):
        self.read()
        self._stream = object()

    def read(self):
        return self._stream


class StreamRequest(StreamBase):
    def __init__(self):
        self._stream = object()


class NestedFunctionNamedLikeMethod:
    def __init__(self):
        self.helper()
        self.later = 1

    def helper(self):
        return None

    def run(self):
        def helper():
            return self.later

        return helper()


def identity(func):
    return func


class DecoratedCalledMethod:
    def __init__(self):
        self.use_later()  # [access-member-before-definition]
        self.later = 1

    @identity
    def use_later(self):
        return self.later


class CalledMethodReadsTwoMembers:
    def __init__(self):
        self.use_both()  # [access-member-before-definition, access-member-before-definition]
        self.first = 1
        self.second = 2

    def use_both(self):
        return self.first + self.second


class CalledMethodAssignsFirst:
    def __init__(self):
        self.setup()
        self.later = 1

    def setup(self):
        self.later = 0
        return self.later


class CalledOutsideInit:
    def reset(self):
        self.use_later()

    def __init__(self):
        self.later = 1

    def use_later(self):
        return self.later


class StoredGenerators:
    """The body of a generator does not run before the first iteration."""

    def __init__(self):
        self._iterator = self.stream()
        self._annotated: object = self.stream()
        self._async_iterator = self.async_stream()
        self.later = 1

    def stream(self):
        yield self.later

    async def async_stream(self):
        yield self.later


class ScheduledCoroutine:
    """The body of a coroutine does not run before it is awaited."""

    def __init__(self, loop):
        self._task = loop.create_task(self.run())
        self.later = 1

    async def run(self):
        return self.later


def run_generator(func):
    return lambda self: list(func(self))


class ConsumedGenerator:
    def __init__(self):
        self.values = list(self.stream())  # [access-member-before-definition]
        for value in self.stream():  # [access-member-before-definition]
            print(value)
        self.first, self.second = self.stream()  # [access-member-before-definition]
        self.result = self.run_now()  # [access-member-before-definition]
        self.later = 1

    def stream(self):
        yield self.later

    @run_generator
    def run_now(self):
        yield self.later


class StoredMethodResult:
    def __init__(self):
        self.value = self.use_later()  # [access-member-before-definition]
        self.later = 1

    def use_later(self):
        return self.later
