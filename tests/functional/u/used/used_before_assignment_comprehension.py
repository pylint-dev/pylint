"""Comprehension iterables and conditions run before later loop targets are bound."""


def invalid_list(data):
    return [x for x in data if y for y in data]  # [used-before-assignment]


def invalid_set(data):
    return {x for x in data if y > 0 for y in data}  # [used-before-assignment]


def invalid_dict(data):
    return {x: y for x in data if y for y in data}  # [used-before-assignment]


def invalid_generator(data):
    return (x for x in data if y for y in data)  # [used-before-assignment]


def invalid_iterable(data):
    return [x for x in data for y in range(z) for z in data]  # [used-before-assignment]


def invalid_iterable_name(data):
    return [x for x in data for y in z for z in data]  # [used-before-assignment]


def invalid_own_iterable(data):
    return [x for x in data for y in range(y)]  # [used-before-assignment]


def invalid_unpacking(data):
    return [x for x in data if y for y, z in data]  # [used-before-assignment]


def invalid_after_element_visit(data):
    return [y for x in data if y for y in data]  # [used-before-assignment]


def invalid_despite_outer_binding(data, y):
    return [x for x in data if y for y in data]  # [used-before-assignment]


async def invalid_async(data):
    return [x async for x in data if y async for y in data]  # [used-before-assignment]


def valid_condition(data):
    return [x for x in data if x]


def valid_later_iterable(data):
    return [y for x in data for y in range(x)]


def valid_rebinding(data):
    return [x for x in data for x in range(x)]


def valid_element(data):
    return [y for x in data for y in data]


def valid_first_iterable(x):
    return [x for x in x]


def valid_outer_condition(data, condition):
    return [x for x in data if condition]


def valid_lambda(data):
    return [lambda: y for x in data for y in data]


def caught_name_error(data):
    try:
        return [x for x in data if y for y in data]
    except NameError:
        return []
