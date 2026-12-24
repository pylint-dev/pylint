"""Tests for the path-join-with-absolute-path check."""

# pylint: disable=expression-not-assigned

import os
import pathlib
import posixpath
from os.path import join
from pathlib import Path, PurePosixPath

INFERRED_ABSOLUTE_PATH = "/foo"

# os.path.join: only arguments after the first can silently discard a path.
os.path.join("x", "/foo")  # [path-join-with-absolute-path]
os.path.join("x", "/foo", "bar")  # [path-join-with-absolute-path]
join("x", "/foo")  # [path-join-with-absolute-path]
posixpath.join("x", "/foo")  # [path-join-with-absolute-path]
os.path.join("/base", "sub")
os.path.join("x", "foo")
os.path.join("/foo")
# Names are only inferred when check-inferred-path-arguments is enabled.
os.path.join("x", INFERRED_ABSOLUTE_PATH)

# pathlib's division operator has the same behaviour.
pathlib.Path("x") / "/foo"  # [path-join-with-absolute-path]
Path("x") / "/foo"  # [path-join-with-absolute-path]
PurePosixPath("x") / "/foo"  # [path-join-with-absolute-path]
Path("/base") / "sub"
Path("x") / "foo"
Path("x") / INFERRED_ABSOLUTE_PATH
# A plain string on the left is not a pathlib path.
STRING_DIVISION = "x" / "/foo"
# The reflected operator is a plain string operation: the path is on the right.
"/foo" / Path("x")

# Other functions are not path joins.
os.getcwd()
