"""Check implicit-str-concat for annotated assignments."""
# pylint: disable=invalid-name, missing-docstring, too-few-public-methods

SINGLE: str = "a" "b"  # [implicit-str-concat]
PLAIN: str = "ab"
DECLARED_ONLY: str
BYTES: bytes = b"a" b"b"

# Literals on different lines are only reported with
# check-str-concat-over-line-jumps
SPLIT: str = ("a"
              "b")


def function() -> str:
    value: str = "a" "b"  # [implicit-str-concat]
    return value


class Holder:
    attribute: str = "a" "b"  # [implicit-str-concat]
