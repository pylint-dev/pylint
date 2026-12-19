"""Functional tests for looping-through-iterator checker."""

# pylint: disable=missing-docstring,import-outside-toplevel,unused-variable,
# pylint: disable=unnecessary-comprehension,too-few-public-methods


def generator_expression_global_scope():
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for item in gen_ex:  # [looping-through-iterator]
            print(item)


def map_object_global_scope():
    map_obj = map(str, range(3))
    for _i in range(2):
        for item in map_obj:  # [looping-through-iterator]
            print(item)


def filter_object_global_scope():
    filter_obj = filter(None, range(3))
    for _i in range(2):
        for item in filter_obj:  # [looping-through-iterator]
            print(item)


def zip_object_global_scope():
    zip_obj = zip(range(3), "abc")
    for _i in range(2):
        for item in zip_obj:  # [looping-through-iterator]
            print(item)


def iter_object_global_scope():
    my_list = [1, 2, 3]
    iter_obj = iter(my_list)
    for _i in range(2):
        for item in iter_obj:  # [looping-through-iterator]
            print(item)


def iter_callable_sentinel_global_scope():
    from itertools import count

    counter = count(0)

    def get_next():
        return next(counter)

    iter_call_obj = iter(get_next, 3)
    for _i in range(2):
        for item in iter_call_obj:  # [looping-through-iterator]
            print(item)


def nested_consuming_producing_calls():
    import string

    iter1 = map(lambda x: x, string.printable)
    iter2 = set(map(lambda x: x, string.printable))
    for i in range(5):
        for i1, i2 in list(zip(iter1, iter2)): # [looping-through-iterator]
            # iter1 is an iterator produced once and reused here.
            print(i, i1, i2)


def reversed_object_global_scope():
    my_tuple = (1, 2, 3)
    rev_obj = reversed(my_tuple)
    for _i in range(2):
        for item in rev_obj:  # [looping-through-iterator]
            print(item)


def iterator_defined_in_func_before_outer_loop():
    def func():
        gen_ex = (x for x in range(3))
        for _i in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)

    func()


def multiple_levels_of_nesting():
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)


def nested_consumer_producer_calls():
    iter1 = map(lambda x: x, range(5))
    for i in filter(lambda x: x % 2 == 0, map(lambda x: x, range(5))):
        for j, k in zip(iter1, iter(range(5))): # [looping-through-iterator]
            print("i ", i, "j ", j, "k ", k)

def no_warning_iterator_stolen_by_nested_while_loop():
    data_iterator = iter(range(20))  # Defined once, outside all loops
    for i in range(5):
        item = next(data_iterator)
        print(f"Outer loop got: {item}")
        while item < 10:
            item = next(data_iterator)
            print(f"  Inner loop got: {item}")
            if item % 3 == 0:
                break


def no_warning_if_iterator_defined_inside_outer_loop():
    def my_func():
        for _i in range(2):
            gen_ex_inner = (x for x in range(3))
            for item in gen_ex_inner:
                print(item)

    my_func()


def no_warning_for_list_comprehension_or_list_literal():
    my_list_comp = [x for x in range(3)]
    my_list_lit = [1, 2, 3]
    for _i in range(2):
        for item in my_list_comp:
            print(item)
        for item_lit in my_list_lit:
            print(item_lit)


def no_warning_if_iterator_converted_to_set():
    gen_ex = (x for x in range(3))
    list_from_gen = set(map(list, gen_ex))
    for _i in range(2):
        for item in list_from_gen:
            print(item)


def no_warning_for_single_loop():
    gen_ex = (x for x in range(3))
    for item in gen_ex:
        print(item)


def no_warning_for_range_object():
    range_obj = range(3)
    for _i in range(2):
        for item in range_obj:
            print(item)


def no_warning_if_iterator_shadowed_in_outer_loop_list():
    it = (x for x in range(3))
    for i in range(2):
        it = [10, 20, 30]
        for item in it:
            print(i, item)


def no_warning_if_iterator_shadowed_in_outer_loop_generator():
    it = (x for x in range(3))
    for i in range(2):
        it = (i + y for y in range(1))
        for item in it:
            print(i, item)


def no_warning_when_assign_target_is_not_simple_name():
    class MyClass:
        def __init__(self):
            self.my_iter = (x for x in range(3))

        def run(self):
            for i in range(2):
                for item in self.my_iter:
                    print(i, item)

    MyClass().run()


def no_warning_for_comprehension_directly_in_for_loop():
    my_data = [1, 2, 3]
    for i in range(2):
        for item in (x * i for x in my_data):
            print(item)


def re_initialized_iterator_in_outer_loop_no_warn():
    for _i in range(2):
        my_iter = (x for x in range(3))
        for item in my_iter:
            print(item)


def iterator_consumed_once_per_outer_loop_no_warn():
    outer_data = range(2)
    for outer_item in outer_data:
        my_gen = (x for x in range(outer_item, outer_item + 2))
        for item in my_gen:
            print(item)


def non_iterator_overwrites_iter_name_no_warn():
    my_iter = map(str, range(3))
    my_iter = [1, 2, 3]
    for _i in range(2):
        for item in my_iter:
            print(item)


def iterator_used_inner_loop_called_outer_loop():
    def get_numbers_iterator(start):
        return (x for x in range(start, start + 3))

    for i in range(2):
        numbers_iter = get_numbers_iterator(i)
        for num in numbers_iter:
            print(num)


def iterator_consumed_once_per_outer_loop_top_level():
    outer_data = range(2)
    for outer_item in outer_data:
        my_gen = (x for x in range(outer_item, outer_item + 2))
        for item in my_gen:
            print(item)


def list_call_in_loop_no_warning():
    for i in range(5):
        iterator1 = (j for j in [1, 2, 3])
        for j in list(iterator1):
            print("i ", i, "j ", j)


def nested_call_in_loop_no_warning():
    iter1 = map(lambda x: x, list(i for i in [1, 2, 3, 4, 5]))
    iter2 = set(map(lambda x: x, list(i for i in [1, 2, 3, 4, 5])))
    for i1, i2 in zip(iter1, iter2):
        for i in range(5):
            print(i1, i2, i)


def reassign_in_inner_loop_no_warning():
    iter1 = map(lambda x: x, range(5))
    for i in filter(lambda x: x % 2 == 0, map(lambda x: x, range(5))):
        iter1 = map(lambda x: x, range(5))
        for j, k in zip(iter1, iter(range(5))):
            print("i ", i, "j ", j, "k ", k)


def iterator_reinitialized_in_outer_loop_is_safe():
    for i in range(2):
        data = [10, 20, 30, 40]
        my_iter = iter(data)
        for j in range(2):
            print(i, j, next(my_iter))


def iterator_in_deeply_nested_loop_warns():
    # ``my_iter`` is refreshed only on each ``i`` iteration, but the ``j`` loop
    # in between re-runs the consumption without a refresh: the second ``j`` pass
    # always sees an exhausted iterator.
    for i in range(2):
        my_iter = iter([10, 20])
        for j in range(2):
            print(f"j={j}")
            for item in my_iter:  # [looping-through-iterator]
                print(f"  i={i}, item={item}")


def iterator_reinitialized_in_loop_no_warning():
    responses = {"a": [1, 2], "b": [3, 4]}
    for source, results in responses.items():
        results_iter = iter(results)
        for i in range(2):
            item = next(results_iter)
            print(source, i, item)


def no_warning_gen_producer_call_directly_in_loop():
    my_list = [1, 2, 3]
    for _i in range(4):
        for item in map(lambda x: x, my_list):
            print(item)


def for_loop_with_unconditional_return():
    class FieldError(Exception):
        pass

    sources_iter = iter(range(10))

    def get_field(sources_iter):
        for output_field in sources_iter:
            # The inner loop consumes the rest of the iterator
            for source in sources_iter:
                if not isinstance(output_field, source.__class__):
                    raise FieldError("Mixed types")
            # This 'return' guarantees the outer loop only runs once.
            # Therefore, no warning should be emitted.
            return output_field
        return None


def no_warning_inner_loop_under_if():
    # The consuming loop only runs on the first pass. Loops nested under an
    # ``if`` are not analyzed, so no message either way.
    my_iter = iter(range(10))
    for i in range(5):
        if i == 0:
            for item in my_iter:
                print(item)

        if i == 4:
            return


def false_negative_inner_loop_in_try_except():
    # The second pass sees an exhausted iterator, but loops nested under a
    # ``try`` are not analyzed.
    source_iter = iter(range(10))
    for i in range(2):
        try:
            for item in source_iter:
                print(item)
        except StopIteration:
            print("Iterator finished, but loop continues...")


def warns_for_if_else_with_only_one_branch_exiting():
    my_iter = iter(range(10))
    for i in range(2):  # Bug triggers on second iteration (i=1)
        for item in my_iter:  # [looping-through-iterator]
            pass
        if i == 0:  # [no-else-break]
            print("First pass, breaking.")
            break
        else:
            # This path doesn't exit, so the warning should be raised.
            print("Second pass, no break.")


def no_warning_return_after_inner_loop_in_try():
    # The first pass exhausts the iterator then returns, so there is no
    # second pass.
    my_iter = iter(range(10))
    for i in range(2):
        try:
            for item in my_iter:
                if i > 0:
                    raise ValueError
            return
        except ValueError:
            print("Caught error, but continuing loop.")


def false_negative_inner_loop_in_try_finally():
    # The second pass sees an exhausted iterator, but loops nested under a
    # ``try`` are not analyzed.
    my_iter = iter(range(10))
    for i in range(2):
        try:
            for item in my_iter:
                pass
        finally:
            print("Cleanup done.")


def no_warning_return_inner_loop():
    sources_iter = (x for x in range(3))
    for output_field in range(3):
        for source in sources_iter:
            return output_field


def no_warning_conditional_return_inner_loop():
    sources_iter = (x for x in range(3))
    for output_field in range(3):
        for source in sources_iter:
            if source == output_field:
                return source
    return None


def no_warning_break_inner_loop():
    # A cursor: each outer pass resumes where the previous one stopped.
    sources_iter = (x for x in range(3))
    for output_field in range(3):
        for source in sources_iter:
            if source == output_field:
                break
            print(source)


def warning_break_in_loop_nested_in_inner_loop():
    # The ``break`` belongs to the ``while`` loop, not to the consuming loop.
    sources_iter = (x for x in range(3))
    for output_field in range(3):
        for source in sources_iter:  # [looping-through-iterator]
            while True:
                break


def no_warning_break_outer_loop():
    sources_iter = (x for x in range(3))
    for output_field in range(3):
        for source in sources_iter:
            print(source)
        break


def iter_on_list_inner_loop():
    data = [1, 2, 3]
    # 'iter' is in KNOWN_ITERATOR_PRODUCING_FUNCTIONS
    for _i in range(2):
        my_iter = iter(data)
        for item in my_iter:
            print(item)


def no_warning_inner_for_else():
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for item in gen_ex:
            print(item)
        else:
            break


def warning_inner_for_else():
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for item in gen_ex:  # [looping-through-iterator]
            print(item)
        else:                # [useless-else-on-loop]
            print("continue")


def three_level_nesting_warns():
    # The iterator is consumed in the innermost loop and reused across the two
    # enclosing loops. The immediate enclosing loop is enough to trigger the bug.
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)


def three_level_nesting_exit_in_grandparent_still_warns():
    # The unconditional exit lives in the *grandparent* loop, after the middle
    # loop. It does not stop the middle loop from re-running the inner loop with
    # an exhausted iterator, so the warning must still fire.
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)
        return


def three_level_nesting_exit_in_parent_is_safe():
    # The unconditional exit is in the immediate enclosing loop, right after the
    # inner loop, so that loop runs only once. No warning.
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:
                print(item)
            return


def three_level_nesting_redefined_in_grandparent_warns():
    # The iterator is redefined on every *grandparent* iteration, but the middle
    # loop re-runs the consumption without a refresh, so the second ``_j`` pass
    # always sees an exhausted iterator. The redefinition only helps when it
    # happens in the loop immediately enclosing the consumption.
    for _i in range(2):
        gen_ex = (x for x in range(3))
        for _j in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)


def three_level_nesting_break_in_parent_warns():
    # ``break`` only stops the middle loop: the outer loop re-enters it and the
    # innermost loop then sees an exhausted iterator.
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)
            break


def three_level_nesting_break_in_parent_and_grandparent_is_safe():
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:
                print(item)
            break
        break


def three_level_nesting_break_in_parent_redefined_in_grandparent_is_safe():
    for _i in range(2):
        gen_ex = (x for x in range(3))
        for _j in range(2):
            for item in gen_ex:
                print(item)
            break


async def async_function_warns():
    gen_ex = (x for x in range(3))
    for _i in range(2):
        for item in gen_ex:  # [looping-through-iterator]
            print(item)


def user_generator_function_warns():
    # A call to a user-defined generator function returns a one-shot generator,
    # so reusing it in a nested loop exhausts it just like the builtins.
    def my_gen():
        yield from range(3)

    gen = my_gen()
    for _i in range(2):
        for item in gen:  # [looping-through-iterator]
            print(item)


def regular_function_returning_list_no_warn():
    # A regular function (no ``yield``) returning a fresh list is re-iterable.
    def make_list():
        return [1, 2, 3]

    data = make_list()
    for _i in range(2):
        for item in data:
            print(item)


def enumerate_object_global_scope():
    enum_obj = enumerate(range(3))
    for _i in range(2):
        for idx, item in enum_obj:  # [looping-through-iterator]
            print(idx, item)


def itertools_chain_object_global_scope():
    import itertools

    chain_obj = itertools.chain([1, 2], [3, 4])
    for _i in range(2):
        for item in chain_obj:  # [looping-through-iterator]
            print(item)


def outer_loop_over_same_iterator_is_safe(iterable):
    # The inner loop drains the iterator the outer loop is walking, so the
    # outer loop stops right after: the inner loop never runs twice.
    it = iter(iterable)
    for first in it:
        for item in it:
            print(first, item)


def outer_loop_over_same_iterator_inside_repeating_loop_warns(iterable):
    it = iter(iterable)
    for _i in range(2):
        for first in it:  # [looping-through-iterator]
            for item in it:
                print(first, item)


def loop_between_outer_and_inner_over_same_iterator_warns(iterable):
    it = iter(iterable)
    for first in it:
        for _i in range(2):
            for item in it:  # [looping-through-iterator]
                print(first, item)


async def async_generator():
    yield 1
    yield 2


async def async_iterator_in_nested_async_for():
    numbers = async_generator()
    for _i in range(2):
        async for number in numbers:  # [looping-through-iterator]
            print(number)


async def async_iterator_refreshed_in_outer_async_for(items):
    async for _item in items:
        numbers = async_generator()
        async for number in numbers:
            print(number)


def iterator_refreshed_after_inner_loop_is_safe(files):
    # The iterator is recreated at the end of every outer iteration, so the
    # inner loop always consumes a fresh one.
    lines = map(str.strip, files)
    for name in files:
        for line in lines:
            print(name, line)
        lines = map(str.strip, files)


def three_level_nesting_refreshed_after_inner_loop_is_safe(files):
    gen_ex = (x for x in files)
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:
                print(item)
            gen_ex = (x for x in files)


def three_level_nesting_refreshed_after_middle_loop_warns(files):
    # The refresh only happens once the middle loop is done, so the second
    # ``_j`` pass still sees an exhausted iterator.
    gen_ex = (x for x in files)
    for _i in range(2):
        for _j in range(2):
            for item in gen_ex:  # [looping-through-iterator]
                print(item)
        gen_ex = (x for x in files)


def iterator_conditionally_refreshed_after_inner_loop_warns(files):
    lines = map(str.strip, files)
    for name in files:
        for line in lines:  # [looping-through-iterator]
            print(name, line)
        if name:
            lines = map(str.strip, files)
