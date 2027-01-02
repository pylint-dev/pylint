"""Check import placement after an assert statement."""
# pylint: disable=unused-import

import sys

assert sys.path
import os  # [wrong-import-position]
