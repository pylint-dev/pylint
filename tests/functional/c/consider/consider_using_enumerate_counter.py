"""Emit ``consider-using-enumerate`` for a counter incremented by hand (#8430)."""

# pylint: disable=missing-docstring, unused-variable, unnecessary-pass, too-few-public-methods
# pylint: disable=cell-var-from-loop, global-statement, invalid-name

COUNTER = 0


def increment_first(cases):
    i = 0
    for case in cases:  # [consider-using-enumerate]
        i += 1
        print(i, case)


def increment_last(cases):
    index = 10
    for case in cases:  # [consider-using-enumerate]
        print(index, case)
        index += 1


def counter_read_before_initialization(cases):
    i = len(cases)
    print(i)
    i = 0
    for case in cases:  # [consider-using-enumerate]
        i += 1
        print(i, case)


async def in_async_function(cases):
    i = 0
    for case in cases:  # [consider-using-enumerate]
        i += 1
        print(i, case)


# Not a counting loop: no message.


def not_right_before_the_loop(cases):
    i = 0
    print("start")
    for case in cases:
        i += 1
        print(i, case)


def first_statement_in_function(cases):
    for case in cases:
        print(case)


def initialized_to_a_float(cases):
    i = 0.0
    for case in cases:
        i += 1
        print(i, case)


def initialized_to_a_bool(cases):
    i = False
    for case in cases:
        i += 1
        print(i, case)


def initialized_from_a_name(cases, start):
    i = start
    for case in cases:
        i += 1
        print(i, case)


def multiple_targets(cases):
    i = j = 0
    for case in cases:
        i += 1
        print(i, j, case)


def incremented_by_two(cases):
    i = 0
    for case in cases:
        i += 2
        print(i, case)


def incremented_by_true(cases):
    i = 0
    for case in cases:
        i += True
        print(i, case)


def decremented(cases):
    i = 0
    for case in cases:
        i -= 1
        print(i, case)


def other_variable_incremented(cases):
    j = 0
    i = 0
    for case in cases:
        j += 1
        print(i, j, case)


def incremented_in_the_middle(cases):
    i = 0
    for case in cases:
        print(i, case)
        i += 1
        print(i, case)


def incremented_twice(cases):
    i = 0
    for case in cases:
        i += 1
        print(i, case)
        i += 1


def reassigned_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        print(i, case)
        i = i * 2


def counter_never_read(cases):
    i = 0
    for case in cases:
        print(case)
        i += 1


def counter_is_the_loop_target(cases):
    i = 0
    for i in cases:
        i += 1
        print(i)


def counter_in_the_iterable(cases):
    i = 0
    for case in cases[i:]:
        i += 1
        print(i, case)


def used_after_the_loop(cases):
    count = 0
    for case in cases:
        print(count, case)
        count += 1
    return count


def deleted_after_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        print(i, case)
    del i


def used_in_a_nested_scope_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        print(lambda: i, case)


def used_in_a_comprehension_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        print([i for _ in case])


def used_by_a_function_defined_before(cases):
    def get_counter():
        return i

    i = 0
    for case in cases:
        i += 1
        print(get_counter(), case)


def global_counter(cases):
    global COUNTER
    COUNTER = 0
    for case in cases:
        COUNTER += 1
        print(COUNTER, case)


def nonlocal_counter(cases):
    i = 0

    def count():
        nonlocal i
        i = 0
        for case in cases:
            i += 1
            print(i, case)

    count()
    return i


def conditional_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        if case:
            print(i, case)


def conditional_expression_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        print(i if case else None)


def continue_in_the_loop(cases):
    i = 0
    for case in cases:
        print(i, case)
        continue
        i += 1  # pylint: disable=unreachable


def break_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        print(i, case)
        break


def try_in_the_loop(cases):
    i = 0
    for case in cases:
        i += 1
        try:
            print(i, case)
        except ValueError:
            pass


def with_an_else_clause(cases):
    i = 0
    for case in cases:
        i += 1
        print(i, case)
    else:  # pylint: disable=useless-else-on-loop
        print("done")


def nested_in_another_loop(groups):
    for cases in groups:
        i = 0
        for case in cases:
            i += 1
            print(i, case)


def nested_in_a_while_loop(cases):
    while cases:
        i = 0
        for case in cases:
            i += 1
            print(i, case)
        cases = cases[1:]


def contains_another_loop(groups):
    i = 0
    for cases in groups:
        i += 1
        for case in cases:
            print(i, case)


MODULE_COUNTER = 0
for module_case in range(3):
    MODULE_COUNTER += 1
    print(MODULE_COUNTER, module_case)


class InClassBody:
    j = 0
    for class_case in range(3):
        j += 1
        print(j, class_case)
