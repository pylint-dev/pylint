"""Check import placement after an augmented assignment."""
# pylint: disable=unused-import

import sys

sys.path += ["fruits"]
import os  # [wrong-import-position]
