"""Check for else branches on loops with break and return only."""


def test_return_for():
    """else + return is not acceptable."""
    for i in range(10):
        if i % 2:
            return i
    else:  # [useless-else-on-loop]
        print('math is broken')
    return None

def test_return_while():
    """else + return is not acceptable."""
    while True:
        return 1
    else:  # [useless-else-on-loop]
        print('math is broken')
    return None


while True:
    def short_fun():
        """A function with a loop."""
        for _ in range(10):
            break
else:  # [useless-else-on-loop]
    print('or else!')


while True:
    while False:
        break
else:  # [useless-else-on-loop]
    print('or else!')

for j in range(10):
    pass
else:  # [useless-else-on-loop]
    print('fat chance')
    for j in range(10):
        break


def test_return_for2():
    """no false positive for break in else

    https://bitbucket.org/logilab/pylint/issue/117/useless-else-on-loop-false-positives
    """
    for i in range(10):
        for _ in range(i):
            if i % 2:
                break
        else:
            break
    else:
        print('great math')


def test_break_in_orelse_deep():
    """no false positive for break in else deeply nested
    """
    for _ in range(10):
        if 1 < 2:  # pylint: disable=comparison-of-constants
            for _ in range(3):
                if 3 < 2:  # pylint: disable=comparison-of-constants
                    break
            else:
                break
    else:
        return True
    return False


def test_break_in_orelse_deep2():
    """should rise a useless-else-on-loop message, as the break statement is only
    for the inner for loop
    """
    for _ in range(10):
        if 1 < 2:  # pylint: disable=comparison-of-constants
            for _ in range(3):
                if 3 < 2:  # pylint: disable=comparison-of-constants
                    break
            else:
                print("all right")
    else:  # [useless-else-on-loop]
        return True
    return False


def test_break_in_orelse_deep3():
    """no false positive for break deeply nested in else
    """
    for _ in range(10):
        for _ in range(3):
            pass
        else:
            if 1 < 2:  # pylint: disable=comparison-of-constants
                break
    else:
        return True
    return False


async def test_async_for_return(ait):
    """else clause on an async for is as useless as on a for"""
    async for i in ait:
        if i:
            return i
    else:  # [useless-else-on-loop]
        print("no break")
    return None


def test_inline_else_for(items):
    """the message is on the line of an inline else"""
    for item in items:
        print(item)
    else: print("done")  # [useless-else-on-loop]


def test_inline_else_while(value):
    """the message is on the line of an inline else after a while loop"""
    while value:
        value -= 1
    else: print("done")  # [useless-else-on-loop]


def test_inline_else_disabled(items):
    """an inline disable on the else line suppresses the message"""
    for item in items:
        print(item)
    else: print("done")  # pylint: disable=useless-else-on-loop


def test_inline_else_after_comment(items):
    """a comment between the loop body and an inline else"""
    for item in items:
        print(item)
    # No break occurred
    else: print("done")  # [useless-else-on-loop]


def test_inline_else_after_blank_line(items):
    """a blank line between the loop body and an inline else"""
    for item in items:
        print(item)

    else: print("done")  # [useless-else-on-loop]


def test_else_followed_by_comment(items):
    """a comment between the else keyword and its first statement"""
    for item in items:
        print(item)
    else:  # [useless-else-on-loop]
        # No break occurred
        print("done")
