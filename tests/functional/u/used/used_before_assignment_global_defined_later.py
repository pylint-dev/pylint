"""A function runs after the module body, so a global that it assigns can be
defined further down in the module.
"""
# pylint: disable=global-statement, global-variable-undefined, invalid-name
# pylint: disable=missing-function-docstring, unused-argument, used-prior-global-declaration


def augmented_assignment():
    global COUNTER
    COUNTER += 1
    return COUNTER


def read_then_assign():
    global LOADED
    if LOADED:
        return
    LOADED = True


def assign_from_itself():
    global TOTAL
    TOTAL = TOTAL + 1


def delete():
    global CACHE
    del CACHE


def replace_function():
    global callback
    previous = callback
    callback = None
    return previous


def assigned_in_nested_function():
    global STATE  # pylint: disable=global-variable-not-assigned
    print(STATE)

    def inner():
        global STATE
        STATE = 1

    return inner


def assigned_under_main_guard():
    global DEBUG
    DEBUG += 1


COUNTER = 0
LOADED: bool = False
TOTAL = 0
CACHE = {}
STATE = 0


def callback():  # pylint: disable=function-redefined
    """Replaced by ``replace_function``."""


if __name__ == "__main__":
    DEBUG = 0


# The signature is evaluated in the module body, before the definition
def default_value(value=DEFAULT):  # [used-before-assignment]
    global DEFAULT
    DEFAULT = value


DEFAULT = 1


# No value is ever assigned at the module level
def never_defined():
    global MISSING
    print(MISSING)  # [used-before-assignment]
    MISSING = 1


def never_defined_augmented():
    global MISSING_COUNTER
    MISSING_COUNTER += 1  # [undefined-variable]


def only_annotated():
    global ANNOTATED
    print(ANNOTATED)  # [used-before-assignment]
    ANNOTATED = 1


ANNOTATED: int


# The function already assigned the name before reading it
def assigned_first():
    global WALRUS
    WALRUS = 1
    print(WALRUS)


OTHER = (WALRUS := 1) if False else 2  # pylint: disable=using-constant-test
