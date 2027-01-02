"""An access is correct if a single inferred owner is ignored for no-member."""
# pylint: disable=missing-docstring, too-few-public-methods

import argparse
from xml.dom import minidom


class DynamicError(Exception):
    """Its members are set dynamically: it is in the ignored-classes option."""


class Plain:
    pass


def check_ignored_class(flag):
    print((DynamicError() if flag else Plain()).member)
    print((Plain() if flag else DynamicError()).member)
    print((Plain if flag else DynamicError).member)
    print(DynamicError().member)
    print(Plain().member)  # [no-member]
    print((Plain() if flag else ValueError()).member)  # [no-member, no-member]


def check_caught_exception(func):
    # https://github.com/pylint-dev/pylint/issues/1276
    try:
        return func()
    except (ValueError, DynamicError) as error:
        return error.node


class IgnoredByDefault:
    """``argparse.Namespace`` is in the default value of ignored-classes."""

    def __init__(self):
        self.args = argparse.Namespace()

    def reset(self):
        self.args = ()

    def use(self):
        return self.args.verbose


def check_ignored_module(flag):
    print((Plain() if flag else minidom.Document()).member)
    print((Plain() if flag else minidom).member)


def check_other_accesses(flag):
    owner = Plain() if flag else DynamicError()
    owner.counter += 1
    del owner.counter
