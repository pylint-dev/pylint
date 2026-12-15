"""Attributes assigned on a metaclass that cannot be inferred make the
metaclass lookup raise ``InferenceError``. Checkers that only caught
``NotFoundError`` from ``getattr`` (or called ``has_dynamic_getattr``)
crashed instead of treating the attribute as unknown.
"""

# pylint: disable=missing-docstring,undefined-variable,too-few-public-methods
# pylint: disable=consider-using-f-string,expression-not-assigned


class MatchMeta(type):
    pass


MatchMeta.__match_args__, _ = foo


class MatchClass(metaclass=MatchMeta):
    pass


match MatchClass():
    case MatchClass(1):
        pass


class GetattrMeta(type):
    pass


GetattrMeta.__getattr__, _ = foo


class WithDynamicGetattr(metaclass=GetattrMeta):
    pass


print(WithDynamicGetattr.missing_attribute)

for _ in WithDynamicGetattr():
    pass

print("{0.missing_attribute}".format(WithDynamicGetattr()))


class EnterMeta(type):
    pass


EnterMeta.__enter__, _ = foo


class WithUninferableEnter(metaclass=EnterMeta):
    pass


with WithUninferableEnter:
    pass


class AsyncEnterMeta(type):
    pass


AsyncEnterMeta.__aenter__, _ = foo


class WithUninferableAsyncEnter(metaclass=AsyncEnterMeta):
    pass


async def use_uninferable_async_enter():
    async with WithUninferableAsyncEnter:
        pass


class FormatMeta(type):
    pass


FormatMeta.missing_attribute, _ = foo


class FormatClass(metaclass=FormatMeta):
    pass


print("{0.missing_attribute}".format(FormatClass))


class SlotsMeta(type):
    pass


SlotsMeta.x, _ = foo


class SlotsClass(metaclass=SlotsMeta):
    __slots__ = ("y",)

    def __init__(self):
        self.x = 1


class ReversedMeta(type):
    pass


ReversedMeta.__reversed__, _ = foo


class ReversedClass(metaclass=ReversedMeta):
    pass


reversed(ReversedClass)
