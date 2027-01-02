# pylint: disable=missing-module-docstring
import math

VALUE = 1

print(f"some value {VALUE}")
print(f'pi: {math.pi:.3f}')

print(f"ERROR")  # [f-string-without-interpolation]

# Adjacent literals form a single JoinedStr, even when only one needs the prefix.
PREFIX = f"prefix" f"{VALUE}"  # [f-string-without-interpolation]
SUFFIX = f"{VALUE}" f"suffix"  # [f-string-without-interpolation]
BOTH = (
    Fr"before"  # [f-string-without-interpolation]
    f"{VALUE:.2f}"
    f"{{after}}"  # [f-string-without-interpolation]
)
MIXED = "π" f"" f"{VALUE}"  # [f-string-without-interpolation]
VALID = "prefix" f"{VALUE}" f"{{{VALUE + 1}}}" "suffix"
NESTED = f"{f'inner'}"
ALL_PLAIN = f"just" f" text"  # [f-string-without-interpolation]
# +1: [f-string-without-interpolation]
TRIPLE = f"""π
β""" f"{VALUE=}"
NAMED = f"\N{GREEK SMALL LETTER PI}" f"{VALUE}"  # [f-string-without-interpolation]
