"""Test deprecated classes from Python 3.3."""
# pylint: disable=unused-import,import-error,no-name-in-module,abstract-class-instantiated

import select
import socket
import socket as network  # pylint: disable=reimported
from collections import Iterable  # [deprecated-class]
from socket import error  # [deprecated-class]

import collections.Set  # [deprecated-class]


class StorageError(IOError):  # [deprecated-class]
    """The builtin aliases of OSError are reported wherever they are used."""


def raise_alias(name):
    """The alias is reported once when it is called."""
    if name:
        raise EnvironmentError(name)  # [deprecated-class]
    raise socket.error(name)  # [deprecated-class]


def catch_alias(function):
    """Each deprecated class of an except clause is reported."""
    try:
        function()
    except select.error:  # [deprecated-class]
        pass

    try:
        function()
    except (ValueError, socket.error):  # [deprecated-class]
        pass

    try:
        function()
    except (OSError, ValueError):
        pass


def catch_own_class(function):
    """A name that is not the builtin is not deprecated."""

    class IOError(Exception):  # pylint: disable=redefined-builtin
        """Not an alias of OSError."""

    try:
        function()
    except IOError:
        pass


def catch_renamed_module(function):
    """The module is recognized under another name."""
    try:
        function()
    except network.error:  # [deprecated-class]
        pass


def report_missing_option(parser, resources):
    """A variable named like a module is not this module."""
    select = parser.add_parser("select")  # pylint: disable=redefined-outer-name
    select.error("the option is missing")
    for resource in resources:
        resource.error("not found")


def catch_error_of_parameter(function, socket):  # pylint: disable=redefined-outer-name
    """A parameter named like a module is not this module."""
    try:
        function()
    except socket.error:
        pass


try:
    WINDOWS_ERROR = WindowsError
except NameError:
    WINDOWS_ERROR = None
