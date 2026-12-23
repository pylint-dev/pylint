"""Regression tests for parenthesizing unnecessary-negation suggestions."""
a, b = 1, 2
if not (a or b) == 1:  # [unnecessary-negation]
    pass
if not 2 == (a if a else b):  # [unnecessary-negation]
    pass
if not (a < b) == (b > a):  # [unnecessary-negation]
    pass
