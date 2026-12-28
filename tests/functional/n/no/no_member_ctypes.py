"""Check dynamically generated ctypes fields on PyPy (issue #7527)."""
from ctypes import Structure, c_int


class Record(Structure):
    """A structure with a single integer field."""
    _fields_ = [("value", c_int)]


def increment(address):
    """Update a field on a structure obtained from an address."""
    record = Record.from_address(address)
    record.value += 1
