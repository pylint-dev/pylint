"""Regression test for malformed escapes in valid-magic-values.

A malformed escape in the rcfile (e.g. ``\\x``) used to crash pylint
with a ``UnicodeDecodeError`` instead of being kept literally.
"""

# pylint: disable=missing-docstring,invalid-name
var = 7
shouldnt_raise = var == "\\x"
should_raise = var == 42  # [magic-value-comparison]
