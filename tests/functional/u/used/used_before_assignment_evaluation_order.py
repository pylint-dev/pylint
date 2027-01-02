"""The value of an assignment is evaluated before its targets (#8486)."""
# pylint: disable=missing-function-docstring, invalid-name, too-few-public-methods


class Data(dict):
    """A dict with an attribute."""

    attribute = None


def assigned_in_value(data):
    data[key1] = data.get(key1 := "name", 0)
    data[key2] = data[0] = (key2 := "name")
    data[key3], data[0] = (key3 := "name"), 1
    data[key4]: str = (key4 := "name")
    obj.attribute = (obj := Data())
    data[
        key5
    ] = data.get(
        (key5 := "name")
    )
    data[last] = [last for item in data if (last := item)]


def assigned_in_target(data):
    data[(key1 := "name")] = key1  # [used-before-assignment]
    data[(key2 := "name")] = data.get(key2)  # [used-before-assignment]
    (obj := Data()).attribute = obj  # [used-before-assignment]
    data[(key3 := "name")] = data[key3] = 1


def used_in_value_before_assignment(data):
    data[key1] = (key1 := key1)  # [used-before-assignment]
    data[key2] = data.get(key2, (key2 := "name"))  # [used-before-assignment]


def target_is_evaluated_first(data):
    data[key1] += (key1 := 1)  # [used-before-assignment]
    data[(key2 := "name")] += key2


DATA = {}
DATA[KEY] = DATA.get(KEY := "name", 0)
DATA[(OTHER := "name")] = OTHER  # [used-before-assignment]
