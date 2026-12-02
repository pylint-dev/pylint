"""Regression test for https://github.com/pylint-dev/pylint/issues/10091

The name of a ``type`` statement is a ``TypeAliasType``, which has a
``__value__``, not the aliased class.
Fixed in astroid by pylint-dev/astroid#3374.
"""

type Text = str

print(Text.__value__)
