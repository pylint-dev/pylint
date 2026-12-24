"""Overriding a dataclass field keeps its position in __init__.

Regression test for https://github.com/pylint-dev/pylint/issues/8001
"""
# pylint: disable=missing-docstring
from dataclasses import dataclass


@dataclass
class Link:
    osm: object
    wd: int
    key: str


@dataclass
class NodeLink(Link):
    osm: int


def create_links(osm, wd, key):
    NodeLink(osm, wd, key)
    NodeLink(wd, osm, key)  # [arguments-out-of-order]
