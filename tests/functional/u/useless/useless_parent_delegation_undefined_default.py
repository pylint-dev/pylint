"""Regression test for undefined default names in useless-parent-delegation."""
# pylint: disable=import-error,wildcard-import,unused-wildcard-import,undefined-variable,too-few-public-methods,missing-class-docstring,missing-function-docstring
from missing_module import *


class Base:
    def run(self, timeout=DEFAULT_TIMEOUT):
        return timeout


class Child(Base):
    def run(self, timeout=DEFAULT_TIMEOUT):
        return super().run(timeout=timeout)
