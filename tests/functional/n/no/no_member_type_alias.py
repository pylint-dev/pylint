"""Regression test for https://github.com/pylint-dev/pylint/issues/8455."""

# pylint: disable=invalid-name

import math
from typing import TypeAlias

DictAlias: TypeAlias = dict[int, float]
print(DictAlias.__origin__)
print(DictAlias.nonexistent)  # [no-member]
print("".__origin__)  # [no-member]

IntAlias: TypeAlias = int
print(IntAlias.__origin__)  # [no-member]

TypedNotAlias: int = (1, 2)[0]
print(TypedNotAlias.__origin__)  # [no-member]

not_an_alias = int
print(not_an_alias.__origin__)  # [no-member]

print(math.__origin__)  # [no-member]
