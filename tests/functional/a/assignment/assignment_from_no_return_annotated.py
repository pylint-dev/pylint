"""assignment-from-no-return and assignment-from-none for annotated assignments."""
# pylint: disable=missing-docstring, too-few-public-methods


def no_return():
    print("side effect")


def returns_none():
    return None


def returns_value():
    return 1


NO_RETURN: int = no_return()  # [assignment-from-no-return]
NONE_RETURN: int | None = returns_none()  # [assignment-from-none]
VALUE: int = returns_value()
ANNOTATION_ONLY: int


def function():
    numbers: list[int] = [3, 1, 2]
    result: list[int] = numbers.sort()  # [assignment-from-no-return]
    value: int = no_return()  # [assignment-from-no-return]
    return result, value


class Class:
    attribute: int = no_return()  # [assignment-from-no-return]

    def method(self):
        pass

    def other_method(self):
        value: int = self.method()  # [assignment-from-no-return]
        return value
