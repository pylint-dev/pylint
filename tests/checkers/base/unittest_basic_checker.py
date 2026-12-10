# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Unittest for the environment default detection of the basic checker."""

from __future__ import annotations

import astroid
import pytest
from astroid import nodes

from pylint.checkers.base.basic_checker import _environment_default_value


def _first_default(code: str) -> nodes.NodeNG:
    module = astroid.parse(code)
    function = next(
        node
        for node in module.body
        if isinstance(node, nodes.FunctionDef) and node.name == "f"
    )
    return function.args.defaults[0]


@pytest.mark.parametrize(
    "code,expected",
    [
        ("import os\ndef f(x=os.getenv('A')): pass", "os.getenv()"),
        ("import os\ndef f(x=os.environ['A']): pass", "os.environ[]"),
        ("import os\ndef f(x=os.environ.get('A')): pass", "os.environ.get()"),
        ("import os as o\ndef f(x=o.getenv('A')): pass", "os.getenv()"),
        ("from os import getenv\ndef f(x=getenv('A')): pass", "os.getenv()"),
        ("from os import environ\ndef f(x=environ['A']): pass", "os.environ[]"),
        ("import os\ndef f(x=os.getcwd()): pass", None),
        ("import sys\ndef f(x=sys.environ['A']): pass", None),
        ("from sys import environ\ndef f(x=environ['A']): pass", None),
        ("from os import getcwd\ndef f(x=getcwd['A']): pass", None),
        ("environ = {'A': 1}\ndef f(x=environ['A']): pass", None),
        ("def g(): return {'A': 1}\ndef f(x=g()['A']): pass", None),
        (
            "class C:\n"
            "    @staticmethod\n"
            "    def getenv(name): return name\n"
            "def f(x=C.getenv('A')): pass",
            None,
        ),
    ],
)
def test_environment_default_value(code: str, expected: str | None) -> None:
    assert _environment_default_value(_first_default(code)) == expected
