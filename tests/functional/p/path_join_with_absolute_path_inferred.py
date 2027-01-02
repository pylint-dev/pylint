"""Tests for path-join-with-absolute-path with inferred values."""

# pylint: disable=expression-not-assigned, missing-function-docstring

import os
from pathlib import Path

ABSOLUTE_PATH = "/foo"
RELATIVE_PATH = "foo"


def join_inferred_absolute_path():
    local_path = "/foo"
    os.path.join("x", ABSOLUTE_PATH)  # [path-join-with-absolute-path]
    os.path.join("x", local_path)  # [path-join-with-absolute-path]
    Path("x") / ABSOLUTE_PATH  # [path-join-with-absolute-path]
    Path("x") / local_path  # [path-join-with-absolute-path]
    os.path.join("x", RELATIVE_PATH)
    Path("x") / RELATIVE_PATH
    os.path.join("x", "foo")
    Path("x") / "foo"


def ignore_values_built_at_runtime(prefix):
    os.path.join("x", os.sep)
    os.path.join("x", os.sep + "foo")
    os.path.join("x", f"/{prefix}")
    Path("x") / os.sep
    Path("x") / f"/{prefix}"


def ignore_non_string_inference():
    not_a_string = 1
    os.path.join("x", not_a_string)
    Path("x") / not_a_string


def ignore_non_constant_inference():
    path = Path("y")
    os.path.join("x", path)
    Path("x") / path


def ignore_ambiguous_inference(condition):
    if condition:
        value = "/foo"
    else:
        value = "/bar"
    os.path.join("x", value)
    Path("x") / value
