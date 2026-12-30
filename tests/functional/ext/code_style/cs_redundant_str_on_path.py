"""Test redundant-str-on-path on the file argument of open()."""
# pylint: disable=missing-function-docstring,missing-class-docstring,too-few-public-methods
# pylint: disable=redefined-builtin,unspecified-encoding

import io
from pathlib import Path, PurePath


class CustomPath:
    def __str__(self):
        return "data.txt"


def read_files(unknown):
    path = Path("data.txt")
    with open(str(path)) as first:  # [redundant-str-on-path]
        first.read()
    with io.open(file=str(PurePath("data.txt"))) as second:  # [redundant-str-on-path]
        second.read()
    either = path if unknown else PurePath("other.txt")
    with open(str(either)):  # [redundant-str-on-path]
        pass
    convert = str if unknown else bytes
    with open(convert(path)):
        pass
    opener = open if unknown else io.open_code
    with opener(str(path)):
        pass
    with open(path):
        pass
    with open(str(CustomPath())):
        pass
    with open(str(unknown)):
        pass
    with open(str(Path)):
        pass
    with open(str(1)):
        pass
    with open(str(path if unknown else CustomPath())):
        pass
    with open(bytes(b"data.txt")):
        pass
    with open(str()):
        pass
    with open(str(b"data.txt", encoding="utf-8")):
        pass
    with open(**unknown):
        pass


def shadow_str(str):
    with open(str(Path("data.txt"))):
        pass


def shadow_open(open):
    with open(str(Path("data.txt"))):
        pass
