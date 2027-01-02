# pylint: disable=missing-docstring,import-error,too-few-public-methods

from unknown import Unknown, some_value


def test(argument):
    if argument:
        return 42
    return Unknown


test(some_value).test() # [no-member]


class Ignored:
    pass


class Plain:
    pass


def test_ignored_owner(argument):
    print((Ignored() if argument else Plain()).member)  # [no-member]
    print(Ignored().member)
