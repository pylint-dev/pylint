"""Check import placement after module-level annotations."""
# pylint: disable=unused-import

__version__: str = "1.0"
__all__: list[str] = []
VALUE: int
import os

CONSTANT: bool = True
import datetime  # [wrong-import-position]
from sys import path  # [wrong-import-position]
