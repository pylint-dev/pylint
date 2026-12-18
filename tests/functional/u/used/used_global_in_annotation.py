"""Tests for used-global-in-annotation (W0138)."""
# pylint: disable=missing-docstring, global-statement, too-many-arguments, unused-argument, unused-variable, invalid-name

Alias = int


def update_single(x: Alias) -> None:  # [used-global-in-annotation]
    global Alias
    Alias = str


def update_return(x: int) -> Alias:  # [used-global-in-annotation]
    global Alias
    Alias = str
    return x


def update_multiline(
    pos: Alias,  # [used-global-in-annotation]
    /,
    arg: list[Alias],  # [used-global-in-annotation]
    *args: Alias,  # [used-global-in-annotation]
    kw: Alias | None = None,  # [used-global-in-annotation]
    **kwargs: Alias,  # [used-global-in-annotation]
) -> Alias:  # [used-global-in-annotation]
    global Alias
    Alias = str
    return pos


async def update_async(
    x: Alias,  # [used-global-in-annotation]
) -> Alias:  # [used-global-in-annotation]
    global Alias
    Alias = str
    return x


def local_annassign() -> None:
    val: Alias = 1  # [used-global-in-annotation]
    other: Alias  # [used-global-in-annotation]
    value_use: int = Alias  # [used-prior-global-declaration]
    global Alias
    Alias = str


def after_global() -> None:
    global Alias
    val: Alias = 1
    Alias = str
