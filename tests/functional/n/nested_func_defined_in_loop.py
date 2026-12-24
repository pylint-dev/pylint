"""Check a nested function defined in a loop."""
# pylint: disable=unused-variable,used-before-assignment,global-variable-undefined
# pylint: disable=unnecessary-direct-lambda-call

import asyncio
import functools


def example(args):
    """The check"""
    for i in args:
        def nested():
            print(i)
        nested()
    for i in args:
        print(i)


def called_later_in_the_block(args):
    """Each call runs in the iteration that defined the function."""
    for i in args:
        def nested():
            return i
        if nested():
            print(nested())
        for _ in range(2):
            print([nested() for _ in range(2)])


def defined_in_a_branch(args):
    """The call follows the definition in the same block."""
    for i in args:
        if i:
            def nested():
                return i
            nested()


def recursive(args):
    """A recursive call only runs while an outer call runs."""
    for i in args:
        def nested(depth):
            return i if depth == 0 else nested(depth - 1)
        nested(2)


def called_right_away(args):
    """A lambda called where it is defined runs in the current iteration."""
    for i in args:
        print((lambda: i)())


def called_in_a_nested_function(args):
    """A call from an inner function is still a call by name."""
    for i in args:
        def nested():
            print(i)
        def caller():
            nested()
        caller()


def passed_as_argument(args):
    """The nested function escapes when it is used without being called."""
    callbacks = []
    for i in args:
        def nested():
            print(i)  # [cell-var-from-loop]
        nested()
        callbacks.append(nested)
    return callbacks


def returned_after_the_loop(args):
    """Returning the nested function lets the caller run it later."""
    for i in args:
        def nested():
            print(i)  # [cell-var-from-loop]
    return nested


def never_referenced(args):
    """Nothing shows that the nested function is only called."""
    for i in args:
        def nested():
            print(i)  # [cell-var-from-loop]


def decorated(args, registry):
    """A decorator can keep a reference to the nested function."""
    for i in args:
        @registry.register
        def nested():
            print(i)  # [cell-var-from-loop]
        nested()


def partial_application(args):
    """``functools.partial`` keeps a reference to the nested function."""
    for i in args:
        def nested():
            print(i)  # [cell-var-from-loop]
        callback = functools.partial(nested)
    return callback


def generator_function(args):
    """Calling a generator function only creates the generator."""
    generators = []
    for i in args:
        def nested():
            yield i  # [cell-var-from-loop]
        generators.append(nested())
    return generators


def returns_generator_expression(args):
    """A generator expression reads the loop variable only when consumed."""
    generators = []
    for i in args:
        def nested():
            return (i for _ in range(2))  # [cell-var-from-loop]
        generators.append(nested())
    return generators


async def coroutine_function(args):
    """Calling a coroutine function only creates the coroutine."""
    tasks = []
    for i in args:
        async def nested():
            print(i)  # [cell-var-from-loop]
        tasks.append(asyncio.create_task(nested()))
    await asyncio.gather(*tasks)


def deeper_nested_function(args):
    """Only the function defined directly in the loop's scope is considered."""
    callbacks = []
    for i in args:
        def outer():
            def inner():
                print(i)  # [cell-var-from-loop]
            inner()
        callbacks.append(outer)
    return callbacks


def called_before_the_definition(args):
    """The call runs the function of the previous iteration with the new value."""
    for i in args:
        if i:
            print(nested())
        def nested():
            return i  # [cell-var-from-loop]


def called_after_the_loop(args):
    """The last definition may come from an earlier iteration."""
    for i in args:
        if i == 0:
            def nested():
                return i  # [cell-var-from-loop]
            nested()
    return nested()


def called_in_a_generator_expression(args):
    """A generator expression calls the function only when consumed."""
    generators = []
    for i in args:
        def nested():
            return i  # [cell-var-from-loop]
        generators.append(nested() for _ in range(2))
    return generators


def loop_variable_assigned_after_the_definition(args):
    """The call reads the new value, not the value at definition time."""
    for i in args:
        def nested():
            return i  # [cell-var-from-loop]
        i = 0
        nested()


def global_function(args):
    """Code outside this function can call the last definition later."""
    global global_nested
    for i in args:
        def global_nested():
            return i  # [cell-var-from-loop]
        global_nested()


for MODULE_ITEM in range(2):
    def module_nested():
        """Other modules can import and call the last definition."""
        return MODULE_ITEM  # [cell-var-from-loop]
    module_nested()
