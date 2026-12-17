"""Check extra positional arguments passed to object.__init__ via super."""

class Empty:
    pass


class Child(Empty):
    def __init__(self, value, *args):
        super().__init__(value)  # [too-many-function-args]
        super().__init__(self)  # [too-many-function-args]
        super(Child, self).__init__(value)  # [too-many-function-args]
        super().__init__(*(1, 2))  # [too-many-function-args]
        super().__init__()
        super().__init__(*())
        super().__init__(*args)


class CustomInit:
    def __init__(self, value):
        self.value = value


class ValidChild(CustomInit):
    def __init__(self, value):
        super().__init__(value)


class CustomNew:
    def __new__(cls, value):
        return super().__new__(cls)

    def initialize(self):
        # object.__init__ accepts arguments if only __new__ is overridden.
        super().__init__(42)


class Meta(type):
    def __init__(cls, name, bases, namespace):
        super().__init__(name, bases, namespace)


class ExternalParentChild(__import__("unknown").Parent):
    def __init__(self, value):
        super().__init__(value)


class AliasedInit(CustomNew):
    __init__ = object.__init__

    def initialize(self):
        super(AliasedInit, self).__init__(42)


class UnknownInit:
    __init__ = __import__("unknown").initializer

    def initialize(self):
        super().__init__(42)


class ClassBasedSuper:
    def __init__(self):
        super(ClassBasedSuper, ClassBasedSuper).__init__(self)


object.__init__(Empty())
initialize = object.__init__
initialize(Empty())
