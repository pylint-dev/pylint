"""Test detection of redundant nested calls to min/max functions"""

# pylint: disable=redefined-builtin,unnecessary-lambda-assignment

min(1, min(2, 3))  # [nested-min-max]
max(1, max(2, 3))  # [nested-min-max]
min(min(1, 2), 3)  # [nested-min-max]
min(min(min(1, 2), 3), 4)  # [nested-min-max, nested-min-max]
min(1, max(2, 3))
min(1, 2, 3)
min(min(1, 2), min(3, 4))  # [nested-min-max]
min(len([]), min(len([1]), len([1, 2])))  # [nested-min-max]

orig_min = min  # pylint: disable=invalid-name
min = lambda *args: args[0]
min(1, min(2, 3))
orig_min(1, orig_min(2, 3))  # [nested-min-max]

# This is too complicated (for now) as there is no clear better way to write it
max(max(i for i in range(10)), 0)
max(max(max(i for i in range(10)), 0), 1)

# These examples can be improved by splicing
LIST = [1, 2]
max(3, max(LIST))  # [nested-min-max]
max(3, *LIST)

nums = (1, 2,)
max(3, max(nums))  # [nested-min-max]
max(3, *nums)

nums = {1, 2}
max(3, max(nums))  # [nested-min-max]
max(3, *nums)

nums = {1: 2, 7: 10}
max(3, max(nums))  # [nested-min-max]
max(3, *nums)

max(3, max(nums.values()))  # [nested-min-max]
max(3, *nums.values())

LIST2 = [3, 7, 10]
max(3, max(nums), max(LIST2))  # [nested-min-max]

max(3, max([5] + [6, 7]))  # [nested-min-max]
max(3, *[5] + [6, 7])

max(3, max([5] + [i for i in range(4) if i]))  # [nested-min-max]
max(3, *[5] + [i for i in range(4) if i])

max(3, max([5] + list(range(4))))  # [nested-min-max]
max(3, *[5] + list(range(4)))

max(3, max(list(range(4))))  # [nested-min-max]
max(3, *list(range(4)))

# Nesting is useful for finding the maximum in a matrix
# No message if external call has exactly 1 argument
MATRIX = [[1, 2, 3], [4, 5, 6]]
max(max(MATRIX))
max(max(max(MATRIX)))
max(3, max(max(MATRIX)))  # [nested-min-max]
max(max(3, max(MATRIX)))  # [nested-min-max]

# An inner call carrying a keyword argument (e.g. ``key=``) must not be
# flattened: the keyword would be silently dropped and the flattened call
# would change the result, e.g. ``max(1, max(5, 3, key=abs))`` != ``max(1, 5, 3)``.
max(1, max(5, 3, key=abs))
max(1, max([5, 3], key=len))
# Regression guard: a keyword on the *outer* call (inner has none) is still flagged.
max(1, max(5, 3), key=abs)  # [nested-min-max]

# Regression guard: arguments after the splatted inner call must be preserved.
LIST3 = [1, 2, 3]
max(max(LIST3), 5, 7)  # [nested-min-max]
max(4, max(LIST3), 7)  # [nested-min-max]

# Regression guard: an inner call that compares several sequences must be
# flattened WITHOUT splatting -- the sequences are compared as whole objects,
# so ``max([1, 2], max([3, 4], [5, 6]))`` equals ``max([1, 2], [3, 4], [5, 6])``
# (which yields ``[5, 6]``), not the non-equivalent ``max(*[1, 2], *[3, 4],
# *[5, 6])`` (which yields ``6``).
max([1, 2], max([3, 4], [5, 6]))  # [nested-min-max]

# Regression guard: the function can be called through any expression, not only
# through a name or an attribute.
FUNCS = [max]
FUNCS[0](1, FUNCS[0](2, 3))  # [nested-min-max]

import builtins  # pylint: disable=wrong-import-position
builtins.max(1, builtins.max(2, 3))  # [nested-min-max]
