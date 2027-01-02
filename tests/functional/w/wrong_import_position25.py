"""Check import placement after a raise statement."""
# pylint: disable=unused-import,unreachable

raise ValueError
import os  # [wrong-import-position]
