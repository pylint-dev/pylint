"""Check import placement after a del statement."""
# pylint: disable=unused-import

import sys

del sys.path[0]
import os  # [wrong-import-position]
