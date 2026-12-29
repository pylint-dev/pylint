"""Regression test for a false positive of ``unsubscriptable-object``.

``type`` is subscriptable since PEP 585, but the check did not recognise it
when it was imported from ``builtins`` instead of being used as a builtin.
"""

from builtins import type as Type

Alias = dict[Type[int], str]
