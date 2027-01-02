"""Test that ``lost-exception`` is raised in the ``finally`` of a ``try/except*``."""

# pylint: disable=missing-docstring, return-in-finally, break-in-finally


def break_and_return_in_finally(items):
    for item in items:
        try:
            pass
        except* ValueError:
            pass
        finally:
            if item:
                break  # [lost-exception]
            return item  # [lost-exception]
    return None


def break_in_loop_in_finally(items):
    try:
        pass
    except* ValueError:
        pass
    finally:
        for item in items:
            if item:
                break
    return items
