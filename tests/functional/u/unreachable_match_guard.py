"""Regression test for unreachable after a match guard that exits."""
# pylint: disable=missing-function-docstring
import sys


def f(x):
    match x:
        case 1 if sys.exit(1):
            pass
        case _:
            pass
    print("reachable")
