"""Arguments that are replaced before being read are not really used."""

# pylint: disable=missing-function-docstring, missing-class-docstring
# pylint: disable=too-few-public-methods, redefined-argument-from-local


def overwritten_before_read(who):  # [unused-argument]
    who = "world"
    print(who)


def comments_before_assignment(who):  # [unused-argument]
    # The parameter is replaced before it is read.
    print("someone")
    who = "world"
    print(who)


def with_default(who="mundo"):  # [unused-argument]
    who = "world"
    print(who)


def with_annotation(who):  # [unused-argument]
    who: str = "world"
    print(who)


def tuple_assignment(arg):  # [unused-argument]
    arg, other = 1, 2
    return arg + other


def dummy_variable(_unused):
    _unused = "world"
    print(_unused)


def read_before_assignment(who):
    print(who)
    who = "world"


def read_in_rhs(who):
    who = who + "!"


def assigned_to_other(who):
    other = who
    who = "world"
    return other, who


def conditional_assignment(flag, arg):
    if flag:
        arg = "overwritten"
    return arg


def overwritten_in_both_branches(flag, arg):
    if flag:
        arg = "overwritten"
    else:
        arg = "also overwritten"
    return arg


def loop_target(arg):
    for arg in range(3):
        print(arg)


def nested_function_reads(arg):
    def inner():
        return arg

    arg = "world"
    return inner


def augmented_assignment(who):
    who += "!"
    return who


class Klass:
    def method(self, value):  # [unused-argument]
        value = 1
        return value
