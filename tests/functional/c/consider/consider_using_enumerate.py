"""Emit a message for iteration through range and len is encountered."""

# pylint: disable=missing-docstring, import-error, unsubscriptable-object, too-few-public-methods, unnecessary-list-index-lookup, use-yield-from

def bad():
    iterable = [1, 2, 3]
    for obj in range(len(iterable)): # [consider-using-enumerate]
        yield iterable[obj]
    for obj in range(0, len(iterable)): # [consider-using-enumerate]
        yield iterable[obj]


def subscript_as_index(values, matrix):
    # The ``values[i]`` subscript is the index of another subscript, not an
    # augmented-assignment target, so the message is still emitted (#11304).
    for i in range(len(values)): # [consider-using-enumerate]
        print(matrix[values[i]])


class Bad:

    def __iter__(self):
        iterable = [1, 2, 3]
        for i in range(len(iterable)): # [consider-using-enumerate]
            yield iterable[i]

    def test(self):
        for i in range(len(self)): # [consider-using-enumerate]
            yield self[i]


def good():
    iterable = other_obj = [1, 2, 3]
    total = 0
    for obj in range(len(iterable)):
        total += obj
        yield total
        yield iterable[obj + 1: 2]
        yield iterable[len(obj)]
    for obj in iterable:
        yield iterable[obj - 1]

    for index, obj in enumerate(iterable):
        yield iterable[index]
    for index in range(0, 10):
        yield iterable[index + 1]
    for index in range(10):
        yield iterable[index]
    for index in range(len([1, 2, 3, 4])):
        yield index
    for index in range(1, len(iterable)):
        yield index
    for index in range(len(iterable)):
        yield [1, 2, 3][index]
        yield len([1, 2, 3])
    for index in range(len(iterable)):
        yield other_obj[index]

    # pylint: disable=import-outside-toplevel
    from unknown import unknown
    for index in range(unknown(iterable)):
        yield iterable[index]

    for index in range(len(iterable)):
        def test(iterable):
            return iterable[index]  # pylint: disable=cell-var-from-loop
        yield test([1, 2, 3])


class Good:

    def __iter__(self):
        # Should not suggest enumerate on self
        for i in range(len(self)):
            yield self[i]


def does_not_crash_on_range_without_args():
    for elem in range():
        print(elem)

# False negative described in #3657
# https://github.com/pylint-dev/pylint/issues/3657
class MyClass:
    def __init__(self):
        self.my_list = []

my_obj = MyClass()
def my_function(instance: MyClass):
    for i in range(len(instance.my_list)):  # [consider-using-enumerate]
        var = instance.my_list[i]
        print(var)


# False positive described in #11304: an augmented assignment to the
# subscripted element (e.g. ``values[i] *= factor``) cannot usefully be
# rewritten with ``enumerate()`` as the index is still needed to assign
# back into the sequence.
def aug_assign_only(values, factor):
    for i in range(len(values)):
        values[i] *= factor


def chained_aug_assign(values):
    for i in range(len(values)):
        values[i][0] *= 2


class GoodAugAssign:
    def __init__(self):
        self._values = [1, 2, 3]

    def normalize(self, normalization_factor):
        for i in range(len(self._values)):
            self._values[i] *= normalization_factor


# Crash regression: a non-name loop target (here an attribute on a parameter)
# must not crash the checker. https://github.com/pylint-dev/pylint/issues/10099
# The ``other[index]`` subscript in the body is required to reach the code path
# that crashed (the checker only inspects bodies that subscript a name); do not
# remove it or this stops covering the bug.
def loop_into_attribute(obj, items, other, index):
    for obj.idx in range(len(items)):  # no crash, no message
        print(other[index])
