"""``disallowed-name`` is reported even where ``invalid-name`` is skipped."""
# pylint: disable=missing-docstring,too-few-public-methods,global-statement,redefined-outer-name,import-outside-toplevel,method-hidden,super-init-not-called

from typing import Final

# A bare annotation has no value to infer a naming style from.
foo: int  # [disallowed-name]

# Reassigned with an uninferable value among the inferred ones: the
# constant-style check is skipped, the disallowed name is not.
BAZ = {}.keys()  # [disallowed-name]
BAZ = 42  # [disallowed-name]

# Names bound by for/with targets at module level.
for bar in range(3):  # [disallowed-name]
    pass

with open(__file__, encoding="utf-8") as baz:  # [disallowed-name]
    pass


def redefines_import():
    try:
        from os.path import isfile as foo
    except ImportError:
        foo = None  # [disallowed-name]
    return foo


def introduces_global():
    global bar
    bar = 1  # [disallowed-name]


class Base:
    bar = 1  # [disallowed-name]

    def __init__(self):
        self.foo = 1  # [disallowed-name]
        self.baz: Final = 2  # [disallowed-name]

    def foo(self, baz):  # [disallowed-name,disallowed-name]
        return baz


class Child(Base):
    bar = 2  # [disallowed-name]

    def __init__(self):
        self.foo = 2  # [disallowed-name]

    def foo(self, baz):  # [disallowed-name,disallowed-name]
        return baz
