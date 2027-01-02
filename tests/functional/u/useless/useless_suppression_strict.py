"""Tests for useless-suppression with strict-useless-suppression enabled."""
# pylint: enable=useless-suppression
# pylint: disable=unused-import, import-error, wrong-import-order

import uninstalled  # pylint: disable=deprecated-module
import os  # pylint: disable=deprecated-module # [useless-suppression]

# cyclic-import and duplicate-code are only known once all modules are
# checked, so their suppressions are still never reported.
import sys  # pylint: disable=cyclic-import
FIRST = 1  # pylint: disable=duplicate-code
