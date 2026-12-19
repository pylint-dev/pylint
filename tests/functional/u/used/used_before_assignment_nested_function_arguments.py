"""Annotations and defaults of an inner function are evaluated when the outer
function runs, so classes defined later at module level are fine.

Follow-up to https://github.com/pylint-dev/pylint/issues/9391, which fixed
return annotations.
"""
# pylint: disable=missing-function-docstring,missing-class-docstring,too-few-public-methods,unused-argument


def outer() -> None:
    def annotation(arg: ArgAnnotation) -> None:
        pass

    def annotation_with_default(arg: ArgAnnotationDefault = None) -> None:
        pass

    def nested_annotation(arg: list[NestedAnnotation]) -> None:
        pass

    def keyword_only(*, arg: KeywordOnly) -> None:
        pass

    def variadic(*args: Variadic, **kwargs: Variadic) -> None:
        pass

    def positional_only(arg: PositionalOnly, /) -> None:
        pass

    def default(arg=DefaultValue) -> None:
        pass

    def keyword_only_default(*, arg=KeywordOnlyDefault) -> None:
        pass

    print(
        annotation,
        annotation_with_default,
        nested_annotation,
        keyword_only,
        variadic,
        positional_only,
        default,
        keyword_only_default,
    )


class ArgAnnotation:
    pass


class ArgAnnotationDefault:
    pass


class NestedAnnotation:
    pass


class KeywordOnly:
    pass


class Variadic:
    pass


class PositionalOnly:
    pass


class DefaultValue:
    pass


class KeywordOnlyDefault:
    pass


class Method:
    def method(self):
        def inner(arg: MethodInner, other=MethodInnerDefault) -> None:
            pass

        return inner


class MethodInner:
    pass


class MethodInnerDefault:
    pass


# Not nested in a function: evaluated at import time, so still an error.
def top_level_annotation(arg: TopLevel) -> None:  # [used-before-assignment]
    pass


class Direct:
    def method(self, arg: MethodArgument) -> None:  # [used-before-assignment]
        pass

    def method_return(self) -> MethodReturn:  # [used-before-assignment]
        pass

    def method_default(self, arg=MethodDefault) -> None:  # [used-before-assignment]
        pass


def top_level_default(arg=TopLevelDefault) -> None:  # [used-before-assignment]
    pass


class TopLevel:
    pass


class TopLevelDefault:
    pass


class MethodArgument:
    pass


class MethodDefault:
    pass


class MethodReturn:
    pass


def local_class_defined_later():
    def inner(arg: LocalClass) -> None:  # [used-before-assignment]
        pass

    class LocalClass:
        pass

    return inner
