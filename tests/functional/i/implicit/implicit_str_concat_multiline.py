#pylint: disable=missing-docstring,not-callable

TEST_TUPLE = ('a', 'b'  # [implicit-str-concat]
              'c')

# See https://github.com/pylint-dev/pylint/issues/8552.
PARENTHESIZED_IS_OK = [
    "a",
    (
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit,"
        " sed do eiusmod tempor incididunt ut labore et dolore "
    ),
]

# A single argument without a trailing comma is not OK: the parentheses
# belong to the call, not to an explicit grouping of the strings.
# See https://github.com/pylint-dev/pylint/issues/10371.
print(
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit,"  # [implicit-str-concat]
    " sed do eiusmod tempor incididunt ut labore et dolore "
    "magna aliqua. Ut enim ad minim veniam, quis nostrud "
    "exercitation ullamco laboris nisi ut aliquip ex ea "
)

# Implicit concatenated strings on the same line always raises:
print(
    "Lorem ipsum dolor sit amet, ""consectetur adipiscing elit,"  # [implicit-str-concat]
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit,"
    " sed do eiusmod tempor incididunt ut labore et dolore "
    "magna aliqua. Ut enim ad minim veniam, quis nostrud "
    "exercitation ullamco laboris nisi ut aliquip ex ea "
)

# Explicitly wrapping in parens with a trailing comma is OK:
print(
    (
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit,"
        " sed do eiusmod tempor incididunt ut labore et dolore "
        "magna aliqua. Ut enim ad minim veniam, quis nostrud "
        "exercitation ullamco laboris nisi ut aliquip ex ea "
    ),
)

# But NOT OK when there is a trailing comma and NOT wrapped in parens:
print(
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit," # [implicit-str-concat]
    " sed do eiusmod tempor incididunt ut labore et dolore "
    "magna aliqua. Ut enim ad minim veniam, quis nostrud "
    "exercitation ullamco laboris nisi ut aliquip ex ea ",
)

# Parentheses allow line jumps, but do not hide adjacent literals on a later line.
print(
    "first"  # [implicit-str-concat]
    "second" "third"
)


# Call parentheses do not count as explicit grouping, whatever the callable
# expression looks like.
FUNCS = [print]
FUNCS[0](
    "first"  # [implicit-str-concat]
    "second"
)


def get_func():
    return print


get_func()(
    "first"  # [implicit-str-concat]
    "second"
)
{print}(
    "first"  # [implicit-str-concat]
    "second"
)
"callable"(
    "first"  # [implicit-str-concat]
    "second"
)
1(
    "first"  # [implicit-str-concat]
    "second"
)


# Parentheses after a keyword are an explicit grouping, not a call.
def grouped():
    return (
        "first"
        "second"
    )
