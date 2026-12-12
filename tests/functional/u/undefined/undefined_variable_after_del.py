"""A del statement uses a binding but leaves it undefined (issue #7460)."""
# pylint: disable=missing-function-docstring,too-few-public-methods


def deleted_argument(value):
    del value
    print(value)  # [undefined-variable]


def previously_used_local(verbose):
    data = [1, 2]
    print(data)
    del data
    if verbose:
        print(data)  # [undefined-variable]


def rebind_one(first, second):
    del first, second
    first: int = 0
    second: int
    return first, second  # [undefined-variable]


def rebind_from_deleted(value):
    del value
    value = str(value)  # [undefined-variable]
    return value


def shadowed_local():
    item = 1

    def inner(item):
        del item
        return item  # [undefined-variable]

    return inner(item)


FALLBACK = 1


class Example:
    """Unlike function locals, class attributes can fall back to a global name."""
    FALLBACK = 2
    del FALLBACK
    print(FALLBACK)


def conditional_deletion(value, discard):
    if discard:
        del value
    else:
        print(value)
    if not discard:
        print(value)


def deferred_use(value):
    del value

    def read():
        return value

    value = 42
    return read


def local_annotation(kind):
    del kind
    result: kind = 1
    return result


def guarded_use(value):
    del value
    try:
        print(value)
    except NameError:
        pass
    try:
        print(value)
    except UnboundLocalError:
        pass


def restored_by_callback(value):
    def restore():
        nonlocal value
        value = 1

    del value
    restore()
    return value


COUNT = 1


def reset():
    global COUNT  # pylint: disable=global-statement
    COUNT = 0


del COUNT
reset()
print(COUNT)
