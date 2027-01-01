"""Check import placement after module-level annotations."""
# pylint: disable=unused-import

__version__: str = "1.0"
__author__: str
__all__: list[str] = []
__all__ += ["VALUE"]
import json

VALUE: int
import os  # [wrong-import-position]

CONSTANT: bool = True
import datetime  # [wrong-import-position]
from sys import path  # [wrong-import-position]
