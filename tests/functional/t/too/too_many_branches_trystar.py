"""Test that ``except*`` handlers count as branches for ``too-many-branches``."""

# pylint: disable=missing-docstring


def too_many_except_star_branches(value):  # [too-many-branches]
    try:
        value = int(value)
    except* ValueError:
        value = 1
    except* TypeError:
        value = 2
    except* KeyError:
        value = 3
    except* IndexError:
        value = 4
    except* AttributeError:
        value = 5
    except* LookupError:
        value = 6
    except* ArithmeticError:
        value = 7
    except* OSError:
        value = 8
    except* RuntimeError:
        value = 9
    except* EOFError:
        value = 10
    except* ImportError:
        value = 11
    else:
        value += 1
    finally:
        print(value)
    return value


def few_except_star_branches(value):
    try:
        value = int(value)
    except* ValueError:
        value = 0
    else:
        value += 1
    finally:
        print(value)
    return value
