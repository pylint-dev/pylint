# pylint: disable=missing-docstring,invalid-name,using-constant-test

a, b, c, d = 'a b c d'.split()

temp = a # [consider-swap-variables]
a = b
b = temp

temp = a  # only simple swaps are reported
a = b
if True:
    b = a

temp = a  # this is no swap
a = b
b = a

temp = a, b  # complex swaps are ignored
a, b = c, d
c, d = temp

temp = a # [consider-swap-variables]
a = b  # longer swap circles are only reported once
b = temp
temp = a


def temp_is_returned(x, y):
    tmp = x  # the tuple form does not define tmp
    x = y
    y = tmp
    return x, y, tmp


def temp_is_read_in_nested_scope(x, y):
    tmp = x
    x = y
    y = tmp
    return x, y, lambda: tmp


def temp_is_assigned_again_before_the_read(x, y):
    tmp = x  # [consider-swap-variables]
    x = y
    y = tmp
    tmp = x + y
    return tmp
