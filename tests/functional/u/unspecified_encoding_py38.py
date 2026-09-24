"""Warnings for using open() without specifying an encoding"""
# pylint: disable=consider-using-with, too-few-public-methods, invalid-name
import dataclasses
import io
import locale
from pathlib import Path
from typing import Optional

FILENAME = "foo.bar"
open(FILENAME, "w", encoding="utf-8")
open(FILENAME, "wb")
open(FILENAME, "w+b")
open(FILENAME)  # [unspecified-encoding]
open(FILENAME, "wt")  # [unspecified-encoding]
open(FILENAME, "w+")  # [unspecified-encoding]
open(FILENAME, "w", encoding=None)  # [unspecified-encoding]
open(FILENAME, "r")  # [unspecified-encoding]

with open(FILENAME, encoding="utf8", errors="surrogateescape") as f:
    pass

LOCALE_ENCODING = locale.getlocale()[1]
with open(FILENAME, encoding=LOCALE_ENCODING) as f:
    pass

with open(FILENAME) as f:  # [unspecified-encoding]
    pass

with open(FILENAME, encoding=None) as f:  # [unspecified-encoding]
    pass

LOCALE_ENCODING = None
with open(FILENAME, encoding=LOCALE_ENCODING) as f:  # [unspecified-encoding]
    pass

io.open(FILENAME, "w+b")
io.open_code(FILENAME)
io.open(FILENAME)  # [unspecified-encoding]
io.open(FILENAME, "wt")  # [unspecified-encoding]
io.open(FILENAME, "w+")  # [unspecified-encoding]
io.open(FILENAME, "w", encoding=None)  # [unspecified-encoding]

with io.open(FILENAME, encoding="utf8", errors="surrogateescape") as f:
    pass

LOCALE_ENCODING = locale.getlocale()[1]
with io.open(FILENAME, encoding=LOCALE_ENCODING) as f:
    pass

with io.open(FILENAME) as f:  # [unspecified-encoding]
    pass

with io.open(FILENAME, encoding=None) as f:  # [unspecified-encoding]
    pass

LOCALE_ENCODING = None
with io.open(FILENAME, encoding=LOCALE_ENCODING) as f:  # [unspecified-encoding]
    pass

LOCALE_ENCODING = locale.getlocale()[1]
Path(FILENAME).read_text(encoding=LOCALE_ENCODING)
Path(FILENAME).read_text(encoding="utf8")
Path(FILENAME).read_text("utf8")

LOCALE_ENCODING = None
Path(FILENAME).read_text()  # [unspecified-encoding]
Path(FILENAME).read_text(encoding=None)  # [unspecified-encoding]
Path(FILENAME).read_text(encoding=LOCALE_ENCODING)  # [unspecified-encoding]

LOCALE_ENCODING = locale.getlocale()[1]
Path(FILENAME).write_text("string", encoding=LOCALE_ENCODING)
Path(FILENAME).write_text("string", encoding="utf8")

LOCALE_ENCODING = None
Path(FILENAME).write_text("string")  # [unspecified-encoding]
Path(FILENAME).write_text("string", encoding=None)  # [unspecified-encoding]
Path(FILENAME).write_text("string", encoding=LOCALE_ENCODING)  # [unspecified-encoding]

LOCALE_ENCODING = locale.getlocale()[1]
Path(FILENAME).open("w+b")
Path(FILENAME).open()  # [unspecified-encoding]
Path(FILENAME).open("wt")  # [unspecified-encoding]
Path(FILENAME).open("w+")  # [unspecified-encoding]
Path(FILENAME).open("w", encoding=None)  # [unspecified-encoding]
Path(FILENAME).open("w", encoding=LOCALE_ENCODING)


# Tests for storing data about open calls.
# Most of these are regression tests for a crash
# reported in https://github.com/pylint-dev/pylint/issues/5321

# -- Constants
MODE = "wb"
open(FILENAME, mode=MODE)


# -- Functions
def return_mode_function():
    """Return a mode for open call"""
    return "wb"

open(FILENAME, mode=return_mode_function())


# -- Classes
class IOData:
    """Class that returns mode strings"""

    mode = "wb"

    def __init__(self):
        self.my_mode = "wb"

    @staticmethod
    def my_mode_method():
        """Returns a pre-defined mode"""
        return "wb"

    @staticmethod
    def my_mode_method_returner(mode: str) -> str:
        """Returns the supplied mode"""
        return mode


open(FILENAME, mode=IOData.mode)
open(FILENAME, mode=IOData().my_mode)
open(FILENAME, mode=IOData().my_mode_method())
open(FILENAME, mode=IOData().my_mode_method_returner("wb"))
# Invalid value but shouldn't crash, reported in https://github.com/pylint-dev/pylint/issues/5321
open(FILENAME, mode=IOData)


# -- Dataclasses
@dataclasses.dataclass
class IOArgs:
    """Dataclass storing information about how to open a file"""

    encoding: Optional[str]
    mode: str


args_good_one = IOArgs(encoding=None, mode="wb")

# Test for crash reported in https://github.com/pylint-dev/pylint/issues/5321
open(FILENAME, args_good_one.mode, encoding=args_good_one.encoding)

# Positional arguments
open(FILENAME, "w", -1, "utf-8")
open(FILENAME, "w", -1)  # [unspecified-encoding]

Path(FILENAME).open("w", -1, "utf-8")
Path(FILENAME).open("w", -1)  # [unspecified-encoding]

Path(FILENAME).read_text("utf-8")
Path(FILENAME).read_text()  # [unspecified-encoding]

Path(FILENAME).write_text("string", "utf-8")
Path(FILENAME).write_text("string")  # [unspecified-encoding]

# Test for crash reported in https://github.com/pylint-dev/pylint/issues/5731
open(FILENAME, mode=None)  # [bad-open-mode, unspecified-encoding]

# Test for crash reported in https://github.com/pylint-dev/pylint/issues/6414
open('foo', mode=2)  # [bad-open-mode, unspecified-encoding]

# Infer kwargs
KWARGS = {"mode": "rb"}
open(FILENAME, **KWARGS)

KWARGS = {"mode": "w", "encoding": "utf-8"}
open(FILENAME, **KWARGS)
io.open(FILENAME, **KWARGS)
Path(FILENAME).open(**KWARGS)

KWARGS = {"mode": 5}
# KWARGS may have gained an encoding since its assignment
open(FILENAME, **KWARGS)  # [bad-open-mode]
io.open(FILENAME, **KWARGS)  # [bad-open-mode]

KWARGS = {"mode": "wt", "encoding": None}
with open(FILENAME, **KWARGS) as fd:  # [unspecified-encoding]
    pass

Path(FILENAME).open(**KWARGS)  # [unspecified-encoding]

KWARGS = {"encoding": None}
Path(FILENAME).write_text("hello", **KWARGS)  # [unspecified-encoding]

KWARGS = {"encoding": "utf-8"}
Path(FILENAME).write_text("goodbye", **KWARGS)

# No one does it this way, but it is a possibility
KWARGS = {"encoding": None}
Path(FILENAME).read_text(**KWARGS)  # [unspecified-encoding]

KWARGS = {"encoding": "utf-8"}
Path(FILENAME).read_text(**KWARGS)


def open_with_unknown_mode(mode):
    """Don't emit unspecified-encoding when the mode might be binary."""
    open(FILENAME, mode)
    open(FILENAME, mode=mode)
    Path(FILENAME).open(mode)
    Path(FILENAME).open(mode=mode)
    open(FILENAME, mode, encoding=None)


def open_with_text_default(mode="wt"):
    """The default mode is text, so the call needs an encoding."""
    return open(FILENAME, mode)  # [unspecified-encoding]


def open_with_binary_default(mode="wb"):
    """The default mode is binary, no encoding is involved."""
    return open(FILENAME, mode)


def open_with_keyword_only_default(*, mode="r"):
    """Keyword-only parameters carry a default too."""
    return open(FILENAME, mode=mode)  # [unspecified-encoding]


def path_open_with_text_default(mode="w"):
    """The same applies to the pathlib variant."""
    return Path(FILENAME).open(mode)  # [unspecified-encoding]


def open_with_text_default_and_encoding(mode="wt"):
    """An explicit encoding satisfies the check."""
    return open(FILENAME, mode, encoding="utf-8")


def open_with_rebound_mode(mode="wt"):
    """The parameter is rebound, its default no longer describes the mode."""
    mode = mode.replace("t", "b")
    return open(FILENAME, mode)


def open_with_conditional_mode(binary, mode="wt"):
    """The mode depends on a condition, so it stays unknown."""
    if binary:
        mode = "wb"
    return open(FILENAME, mode)


def make_opener(default_mode):
    """A default that cannot be inferred tells nothing about the mode."""

    def open_with_unknown_default(mode=default_mode):
        return open(FILENAME, mode)

    return open_with_unknown_default


def read_text_through_a_name(path, *args, **kwargs):
    """``Path.read_text`` called through a name, not an attribute."""
    read_text = Path.read_text
    read_text(path)
    return read_text(path, *args, **kwargs)


def write_text_through_a_name(path, data):
    """``Path.write_text`` called through a name, not an attribute."""
    write_text = Path.write_text
    write_text(path, data)


def bound_methods_through_a_name():
    """Bound ``Path`` methods called through a name still report."""
    read_text = Path(FILENAME).read_text
    read_text()  # [unspecified-encoding]
    read_text(encoding="utf-8")
    write_text = Path(FILENAME).write_text
    write_text("data")  # [unspecified-encoding]
    write_text("data", encoding="utf-8")


def open_with_forwarded_kwargs(**kwargs):
    """The caller may pass the encoding through ``**kwargs``."""
    return open(FILENAME, **kwargs)


def open_with_opaque_options(options):
    """The options may hold the encoding."""
    return open(FILENAME, **options)


def open_with_opaque_options_and_mode(options):
    """The options may hold the encoding even when the mode is known."""
    return open(FILENAME, "w", **options)


def path_open_with_opaque_options(options):
    """The same applies to the pathlib variant."""
    return Path(FILENAME).open("w", **options)


def open_with_positional_arguments(args):
    """``*args`` may reach the encoding."""
    return open(FILENAME, "w", *args)


def open_with_extra_options(options):
    """A dict literal with a nested ``**`` may hold the encoding."""
    return open(FILENAME, **{"mode": "w", **options})


def open_with_variable_key(key):
    """A dict literal with a variable key may hold the encoding."""
    return open(FILENAME, **{"mode": "w", key: "utf-8"})


open(FILENAME, **{"encoding": "utf-8"})
open(FILENAME, **{"mode": "w", "encoding": "utf-8"})
open(FILENAME, **{"mode": "r"})  # [unspecified-encoding]
open(FILENAME, "w", **{"errors": "strict"})  # [unspecified-encoding]
open(FILENAME, **{"mode": "rb"})
Path(FILENAME).read_text(**{"errors": "strict"})  # [unspecified-encoding]
Path(FILENAME).write_text("text", **{"encoding": "utf-8"})
