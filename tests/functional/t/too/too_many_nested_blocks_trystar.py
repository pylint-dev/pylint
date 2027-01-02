"""Test that ``try/except*`` blocks count as nested blocks for ``too-many-nested-blocks``."""

# pylint: disable=missing-docstring, using-constant-test


def too_many_nested_blocks():
    if 1:  # [too-many-nested-blocks]
        for i in range(10):
            if i == 2:
                while True:
                    try:
                        if True:
                            print(i)
                    except* OSError:
                        pass


def nested_except_star_blocks(items):
    for item in items:  # [too-many-nested-blocks]
        try:
            while item:
                try:
                    if item > 1:
                        try:
                            print(item)
                        except* ValueError:
                            pass
                except* TypeError:
                    pass
        except* KeyError:
            pass


def not_too_many_nested_blocks():
    if 1:
        for i in range(10):
            if i == 2:
                while True:
                    try:
                        print(i)
                    except* OSError:
                        pass
