"""Tests for aliased private imports used as type annotations."""

# pylint: disable=unused-import, missing-docstring, import-error, no-name-in-module
# pylint: disable=wrong-import-position, ungrouped-imports

from argparse import _AttributeHolder as Holder


def show(value: Holder) -> None:
    print(value)


import _private_module as module_alias


def module_show() -> module_alias.Value:
    return None


from _private_types import PublicType as AliasedType


def private_module_show(value: AliasedType) -> None:
    print(value)


from classes import _RuntimeClass as RuntimeClass  # [import-private-name]

runtime_value: RuntimeClass = RuntimeClass()

from classes import _UnusedClass as UnusedClass  # [import-private-name]
