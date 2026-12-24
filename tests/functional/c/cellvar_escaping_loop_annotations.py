"""Before Python 3.14 annotations are evaluated when the function is defined."""
# pylint: disable=missing-docstring


def good_case(classes):
    hooks = []
    for cls in classes:
        def returns(val, _cls=cls) -> cls:
            return _cls(val)

        def parameters(val: cls, *args: list[cls], option: cls, **kwargs: cls):
            return val, args, option, kwargs

        async def returns_async(val, _cls=cls) -> dict[str, cls]:
            return _cls(val)

        def local_variable(val):
            result: cls = val
            return result

        def nested():
            def inner(val):
                result: cls = val
                return result

            return inner

        hooks += [returns, parameters, returns_async, local_variable, nested]
    return hooks


for number in range(10):
    module_level: number = 1


def bad_case(classes):
    hooks = []
    for cls in classes:
        def body(val) -> cls:
            return cls(val)  # [cell-var-from-loop]

        def func():
            def func2(val) -> cls:  # [cell-var-from-loop]
                return val

            return func2

        hooks += [body, func]
    return hooks
