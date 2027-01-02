"""Check dict-init-mutate for annotated assignments."""
# pylint: disable=invalid-name, missing-function-docstring, too-few-public-methods

config: dict[str, int] = {}  # [dict-init-mutate]
config["a"] = 1
config["b"] = 2

settings: dict[str, int] = {"a": 1}  # [dict-init-mutate]
settings["b"] = 2

# No value, nothing to combine
declared: dict[str, int]

# Not mutated right after the initialization
other: dict[str, int] = {}
print(other)
other["a"] = 1

# The value reads the dictionary
recursive: dict[str, object] = {}
recursive["self"] = recursive


def function() -> dict[str, int]:
    counts: dict[str, int] = {}  # [dict-init-mutate]
    counts["one"] = 1
    return counts


class Holder:
    """An annotated class attribute."""

    mapping: dict[str, int] = {}  # [dict-init-mutate]
    mapping["a"] = 1
