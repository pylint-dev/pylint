"""Check that a keyword is not repeated in a function call

This is somehow related to redundant-keyword, but it's not the same.
"""

# pylint: disable=missing-docstring, invalid-name

def test(a, b):
    return a, b

test(1, 24)
test(1, b=24, **{})
test(1, b=24, **{'b': 24}) # [repeated-keyword]

kwargs = {"a": 1, "b": 2}
value = kwargs.pop("b")
test(b=value, **kwargs)

other = {"a": 1, "b": 2}
first = other.pop("a")
test(b=first, **other)  # [repeated-keyword]

print(test(b=1, **other))  # [repeated-keyword]

options = {"b": 2}
saved = options.pop("b")
test(b=saved, **options, **{"b": 3})  # [repeated-keyword]

data = {"b": 2}
saved = data.pop("b")
test(b=data.setdefault("b", saved), **data)  # [repeated-keyword]

mapping = {"b": 2}
saved = mapping.pop("b", (mapping := {"b": 1}))
test(b=saved, **mapping)  # [repeated-keyword]
