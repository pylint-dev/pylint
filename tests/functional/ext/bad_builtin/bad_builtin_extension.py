# pylint: disable=missing-docstring

TEST = map(str, (1, 2, 3)) # [bad-builtin]
TEST1 = filter(str, (1, 2, 3)) # [bad-builtin]


def wrap(map):  # pylint: disable=redefined-builtin
    return lambda text: map(int, sorted(text.split()))


def apply_filters(filters, value):
    return [filter(value) for filter in filters]  # pylint: disable=redefined-builtin
