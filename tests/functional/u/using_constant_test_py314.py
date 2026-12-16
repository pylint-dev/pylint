"""A template string is a Template object, which is always true."""
# pylint: disable=missing-docstring

def greet(name):
    if t"hello {name}":  # [using-constant-test]
        pass
    if t"":  # [using-constant-test]
        pass
    if t"hello " t"{name}":  # [using-constant-test]
        pass
    if f"hello {name}":
        pass
    value = 1 if t"{name}" else 2  # [using-constant-test]
    names = [n for n in name if t"{n}"]  # [using-constant-test]
    return value, names
