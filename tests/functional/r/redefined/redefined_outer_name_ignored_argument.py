"""An argument matching ``ignored-argument-names`` can have the name of an import,
like an imported pytest fixture, see https://github.com/pylint-dev/pylint/issues/1535.
"""
# pylint: disable=missing-function-docstring, unused-import
from os import path as fixture_smtp


def test_ehlo(fixture_smtp):
    assert fixture_smtp


def local_variable():
    fixture_smtp = 1  # [redefined-outer-name]
    return fixture_smtp
