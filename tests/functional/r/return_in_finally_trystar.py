"""Test that ``return-in-finally`` is raised in the ``finally`` of a ``try/except*``."""

# pylint: disable=missing-docstring, lost-exception, inconsistent-return-statements


def return_in_finally(items):
    try:
        return items[1]
    except* IndexError:
        pass
    finally:
        return items[0]  # [return-in-finally]


def nested_return_in_finally(items):
    for item in items:
        try:
            pass
        except* ValueError:
            pass
        finally:
            if item:
                return item  # [return-in-finally]


def no_return_in_finally(items):
    try:
        return items[1]
    except* IndexError:
        return None
    finally:
        print(items)
