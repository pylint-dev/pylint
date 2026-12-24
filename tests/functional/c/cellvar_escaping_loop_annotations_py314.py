"""Since Python 3.14 annotations are evaluated when they are read (PEP 649)."""
# pylint: disable=missing-docstring


def lazy_annotations(classes):
    hooks = []
    for cls in classes:
        def returns(val, _cls=cls) -> cls:  # [cell-var-from-loop]
            return _cls(val)

        def parameters(
            val: cls,  # [cell-var-from-loop]
            *args: list[cls],  # [cell-var-from-loop]
            option: cls,  # [cell-var-from-loop]
            **kwargs: cls,  # [cell-var-from-loop]
        ):
            return val, args, option, kwargs

        async def returns_async(val, _cls=cls) -> dict[str, cls]:  # [cell-var-from-loop]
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
