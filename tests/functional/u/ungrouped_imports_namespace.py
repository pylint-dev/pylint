"""Dotted first and third party modules can share a namespace."""
# pylint: disable=unused-import,import-error,no-name-in-module

import fruit.banana.data
import external
import fruit.banana.tools  # [ungrouped-imports]
from fruit.banana import item
import other

import fruit.apple.data
from external import tool  # [wrong-import-order]
import fruit.apple.tools  # [ungrouped-imports]
import fruit.banana.extra  # [wrong-import-order, ungrouped-imports]
import fruit.apple.extra
import fruit.apple.core, fruit.banana.core as banana  # [multiple-imports, wrong-import-order]
