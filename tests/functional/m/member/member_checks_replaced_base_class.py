"""Regression test: a class that replaces its own base class.

Collecting the similar names for the hint of ``no-member`` followed the cycle in the
ancestors until it ended in a ``RecursionError``. IPython does this with ``pdb.Pdb``.
"""
# pylint: disable=too-few-public-methods


class Original:
    """Docstring."""


class Holder:
    """Docstring."""
    base = Original


class Child(Holder.base):
    """Docstring."""


class GrandChild(Child):
    """Docstring."""
    def show(self):
        """Docstring."""
        return self.missing  # [no-member]


Holder.base = GrandChild
