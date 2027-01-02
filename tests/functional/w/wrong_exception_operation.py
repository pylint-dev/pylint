# pylint: disable=missing-docstring, superfluous-parens


try:
    1/0
except (ValueError | TypeError): # [catching-non-exception,wrong-exception-operation]
    pass

try:
    1/0
except (ValueError + TypeError): # [wrong-exception-operation]
    pass


try:
    1/0
except (ValueError < TypeError): # [wrong-exception-operation]
    pass


# Concatenation of exception type tuples
DIVISION_BY_ZERO = (ZeroDivisionError,)
VALUE_ERROR = (ValueError,)
UNINFERABLE = DIVISION_BY_ZERO | VALUE_ERROR

try:
    1/0
except (ValueError, ) + DIVISION_BY_ZERO:
    pass

try:
    1/0
except (ValueError, ) | DIVISION_BY_ZERO:  # [wrong-exception-operation]
    pass

try:
    1/0
except (ValueError, ) + UNINFERABLE:
    pass


# Concatenation with a tuple built at runtime
RUNTIME_ERRORS = tuple(sorted({TypeError, KeyError}, key=str))

try:
    1/0
except RUNTIME_ERRORS + (ValueError,):
    pass
try:
    1/0
except (ValueError,) + RUNTIME_ERRORS:
    pass
try:
    1/0
except RUNTIME_ERRORS + ValueError:  # [wrong-exception-operation]
    pass


# One of the possible values can't be inferred
try:
    from missing_import import OPTIONAL_ERRORS
except ImportError:
    OPTIONAL_ERRORS = ()

try:
    1/0
except OPTIONAL_ERRORS + (ValueError,):
    pass
