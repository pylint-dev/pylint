"""Test if disable-next only disables messages for the next statement"""
# pylint: disable=missing-function-docstring
# pylint: disable-next=unused-argument, invalid-name
def function_A(arg1, arg2):
    return arg1


# pylint: disable-next=unused-argument,invalid-name
def function_B(arg1, arg2):
    return arg1


# pylint: disable-next=invalid-name, f-string-without-interpolation
def function_C():
    X = "string"  # [unused-variable, invalid-name]
    return f"This should be a normal string"  # [f-string-without-interpolation]


def function_D(arg1, arg2):  # [unused-argument, invalid-name]
    return arg1


def function_E():  # [invalid-name]
    # pylint: disable-next=unused-variable

    test = 43  # [unused-variable]
    blah = 123  # [unused-variable]


# pylint: disable-next=unused-argument, invalid-name
def Function_F(
    arg1,
    arg2,
):
    return arg1


# pylint: disable-next=line-too-long
LONG_CALL = len(
    "a string that is long enough to exceed the one hundred character line limit by a wide margin, really",
)


# pylint: disable-next=all
def Function_G(
    arg1,
    arg2,
):
    X = 1  # [unused-variable, invalid-name]
    return f"This should be a normal string"  # [f-string-without-interpolation]
