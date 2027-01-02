"""With the future import annotations are strings, in all Python versions."""
# pylint: disable=missing-docstring

from __future__ import annotations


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
            def inner(val) -> cls:
                result: cls = val
                return result

            return inner

        hooks += [returns, parameters, returns_async, local_variable, nested]
    return hooks


for number in range(10):
    module_level: number = 1
