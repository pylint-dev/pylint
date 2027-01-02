"""Concatenation around a value can be written as an f-string."""
# pylint: disable=missing-function-docstring


def format_values(number, unknown):
    label = "label"
    print("Add " + label + " to the value")  # [consider-using-f-string]
    print("Add " + str(number) + " to the value")  # [consider-using-f-string]
    print("[" + label + ":" + label + "]")  # [consider-using-f-string]
    print("first" + "second" + "last")
    print("prefix" + unknown + "suffix")
    print(b"[" + bytes(number) + b"]")
    print("prefix" + label)
    print("[" + ",".join([label, label]) + "]")
    print("prefix" + 1 + "suffix")  # pylint: disable=unsupported-binary-operation
    print(unknown + label + "suffix")
