"""Tests for missing-class-docstring"""
# pylint: disable=too-few-public-methods


class Klass:  # [missing-class-docstring]
    pass


class StartsWithStrMethodCall:  # [missing-class-docstring]
    "abc".index("a")
