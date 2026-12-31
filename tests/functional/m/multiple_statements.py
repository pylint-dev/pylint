"""Tests for multiple-statements"""
# pylint: disable=using-constant-test, missing-class-docstring, missing-function-docstring, bare-except
# pylint: disable=unused-argument, function-redefined

from typing import overload

if True: print("Golfing sure is nice")  # [multiple-statements]
if True: pass  # [multiple-statements]
if True: ...  # [multiple-statements]

if True: print("Golfing sure is nice")  # [multiple-statements]
else:
    pass

if True: pass  # [multiple-statements]
else:
    pass

if True: ...  # [multiple-statements]
else:
    pass

# The following difference in behavior is due to black 2024's style
# that reformat pass on multiple line but reformat "..." on a single line
# (only for classes, not for the examples above)
class MyException(Exception): print("Golfing sure is nice")  # [multiple-statements]
class MyError(Exception): pass  # [multiple-statements]
class DebugTrueDetected(Exception): ...

class MyError(Exception): a='a'  # [multiple-statements]

class MyError(Exception): a='a'; b='b'  # [multiple-statements]

try:  #@
    pass
except:
    pass
finally:
    pass


@overload
def concat2(arg1: str) -> str: ...

def concat2(arg1: str) -> str: ...

# Test for multiple statements on finally line
try:
    pass
finally: pass  # [multiple-statements]

# Test for multiple statements on else line
try:
    pass
except:
    pass
else: pass  # [multiple-statements]

# Test for multiple statements on else and finally lines
try:
    pass
except:
    pass
else: pass  # [multiple-statements]
finally: pass  # [multiple-statements]

# Test for multiple statements on case lines
def match_inline(arg):
    match arg:
        case 1: return 1  # [multiple-statements]
        case 2 if arg: return 2  # [multiple-statements]
        case 3: arg = 1; return arg  # [multiple-statements]
        case (
            4 | 5
        ) if arg: return 4
        case (
            6): return 6  # [multiple-statements]
        case _: pass  # [multiple-statements]
    return 0


def match_on_separate_lines(arg):
    match arg:
        case 1:
            return 1
        case 2 if arg:
            return 2
        case [
            1,
            2,
        ]:
            return 3
        case _:
            return 0
