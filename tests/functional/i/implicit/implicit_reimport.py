"""Tests for implicit-reimport: ``import a`` next to an unaliased ``import a.b``."""
# pylint: disable=missing-function-docstring,unused-import,import-outside-toplevel,reimported
# pylint: disable=consider-using-from-import,multiple-imports
import logging  # [implicit-reimport]
import logging.config

import os.path  # not superfluous: no bare ``import os``
import xml.dom
import xml  # [implicit-reimport]

import json
import json.decoder as decoder  # alias does not bind ``json``

import email, email.utils  # [implicit-reimport]

import http.client
import http.server
import http  # [implicit-reimport]

import sqlite3  # [implicit-reimport]
import sqlite3 as sql  # aliased bare import is a different binding
import sqlite3.dbapi2

import typing

if typing.TYPE_CHECKING:
    import concurrent.futures  # only imported by type checkers
import concurrent

try:
    import asyncio.tasks
except ImportError:
    import asyncio


def function():
    import urllib  # [implicit-reimport]
    import urllib.parse


def other_function():
    import urllib.request


def third_function():
    import urllib  # other scope: no ``import urllib.x`` here
