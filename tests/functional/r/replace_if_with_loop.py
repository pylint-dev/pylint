"""Functional tests for the replace-if-with-loop checker."""

# pylint: disable=missing-docstring,invalid-name,too-few-public-methods
# pylint: disable=too-many-branches,too-many-statements,useless-else-on-loop


def bad_cases(numbers):
    if numbers:  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if len(numbers):  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if len(numbers) > 0:  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if len(numbers) != 0:  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if len(numbers) >= 1:  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if 0 < len(numbers):  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if 0 != len(numbers):  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if 1 <= len(numbers):  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if numbers != []:  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if [] != numbers:  # [replace-if-with-loop]
        for number in numbers:
            print(number)

    if numbers != ():  # [replace-if-with-loop]
        for number in numbers:
            print(number)


def good_cases(numbers, other, threshold, flag):
    for number in numbers:
        print(number)

    if numbers is not None:
        for number in numbers:
            print(number)

    if not numbers:
        for number in numbers:
            print(number)

    if numbers == []:
        for number in numbers:
            print(number)

    if numbers != [1]:
        for number in numbers:
            print(number)

    if numbers != other:
        for number in numbers:
            print(number)

    if numbers[0] != []:
        for number in numbers:
            print(number)

    if [] != numbers[0]:
        for number in numbers:
            print(number)

    if len(numbers) == 0:
        for number in numbers:
            print(number)

    if len(numbers) > 1:
        for number in numbers:
            print(number)

    if len(numbers) >= 2:
        for number in numbers:
            print(number)

    if len(numbers) != 1:
        for number in numbers:
            print(number)

    if len(numbers) > threshold:
        for number in numbers:
            print(number)

    if 0 < len(numbers) < 5:
        for number in numbers:
            print(number)

    if bool(numbers):
        for number in numbers:
            print(number)

    if numbers.count(1) > 0:
        for number in numbers:
            print(number)

    if len(numbers[0]):
        for number in numbers:
            print(number)

    if len(numbers, 1):  # pylint: disable=too-many-function-args
        for number in numbers:
            print(number)

    if len():  # pylint: disable=no-value-for-parameter
        for number in numbers:
            print(number)

    if len(obj=numbers):  # pylint: disable=unexpected-keyword-arg
        for number in numbers:
            print(number)

    if len(numbers) != []:
        for number in numbers:
            print(number)

    if numbers:
        print(numbers)
        for number in numbers:
            print(number)

    if numbers:
        for number in numbers:
            print(number)
    else:
        print("empty")

    if numbers:
        for number in numbers:
            if number:
                break
            print(number)
        else:
            print("done")

    if numbers:
        for number in other:
            print(number)

    if numbers:
        for number in numbers[:]:
            print(number)

    if numbers and flag:
        for number in numbers:
            print(number)

    if flag:
        print(flag)
    elif numbers:
        for number in numbers:
            print(number)


def attribute_case(container):
    if container.numbers:
        for number in container.numbers:
            print(number)


async def async_case(numbers):
    if numbers:
        async for number in numbers:
            print(number)
