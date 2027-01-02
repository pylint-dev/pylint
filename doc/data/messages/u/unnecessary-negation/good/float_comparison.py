a = 1.5
b = 2.5
# NaN is unordered, so "not a < b" is not equivalent to "a >= b" for floats.
if not a < b:
    pass
