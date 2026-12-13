"""A callable may return normally even when its fallback is marked NoReturn."""

from typing import NoReturn


def link_function(library, name):
    """Look up a function or return a fallback that raises when called."""
    try:
        return getattr(library, name)
    except AttributeError:

        def missing_function() -> NoReturn:
            raise RuntimeError(f"{name} is unavailable")

        return missing_function


def call_linked_function(library):
    """Calls to a dynamically loaded function can return normally."""
    linked_function = link_function(library, "enable")
    linked_function()
    print("reachable")
