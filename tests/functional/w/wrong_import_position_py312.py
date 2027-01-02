"""Check import placement after a type alias."""
# pylint: disable=unused-import

type Parent = int
import os  # [wrong-import-position]
