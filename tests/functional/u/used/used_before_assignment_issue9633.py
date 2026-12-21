"""``if "x" not in globals(): x = ...`` defines the global ``x`` either way,
unless the body might not bind ``x`` or ``x`` is deleted.

https://github.com/pylint-dev/pylint/issues/9633
"""
# pylint: disable=global-at-module-level, global-statement, global-variable-undefined
# pylint: disable=invalid-name, missing-function-docstring, redefined-builtin
import contextlib
import random

# The three examples from the issue
if __name__ == "__main__":
    global g_object
    if "g_object" not in globals():
        g_object = 1
    g_object += 1

if __name__ == "__main__":
    global h_object
    if "h_object" not in globals():
        h_object = 1
    obj = h_object

if __name__ == "__main__":
    global i_object
    if "i_object" not in globals():
        i_object = 1
    obj = i_object
    i_object += 1

if "j_object" not in globals():
    j_object = 1
print(j_object)


def global_in_function():
    global k_object
    if "k_object" not in globals():
        k_object = 1
    k_object += 1


def local_in_function():
    if "value" not in globals():
        value = 1
    print(value)  # [possibly-used-before-assignment]


def globals_shadowed(globals):
    global l_object
    if "l_object" not in globals():
        l_object = 1
    print(l_object)  # [possibly-used-before-assignment]


def other_name_in_test():
    global m_object
    if "other" not in globals():
        m_object = 1
    print(m_object)  # [possibly-used-before-assignment]


def nested_condition():
    global n_object
    if "n_object" not in globals():
        if random.random():
            n_object = 1
    print(n_object)  # [possibly-used-before-assignment]


def bound_in_loop(items):
    global o_object
    if "o_object" not in globals():
        for item in items:
            o_object = item
    print(o_object)  # [possibly-used-before-assignment]


def bound_in_try():
    global p_object
    if "p_object" not in globals():
        try:
            p_object = int("x")
        except ValueError:
            pass
    print(p_object)  # [possibly-used-before-assignment]


def bound_in_with():
    global q_object
    if "q_object" not in globals():
        with contextlib.suppress(ValueError):
            q_object = int("x")
    print(q_object)  # [possibly-used-before-assignment]


def deleted_in_scope():
    global r_object
    if "r_object" not in globals():
        r_object = 1
    print(r_object)  # [possibly-used-before-assignment]
    r_object = 2
    del r_object
