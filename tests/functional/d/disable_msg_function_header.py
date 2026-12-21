"""Check that block disables on a function header behave consistently.

Regression test for https://github.com/pylint-dev/pylint/issues/3888.
"""


def multiline_no_return_body_unused(
):  # pylint: disable=unused-variable,useless-suppression
    """Disable on closing paren must not silence the function body."""
    i_am_unused = 42  # [unused-variable]


def single_line_body_unused():  # pylint: disable=unused-variable,useless-suppression
    """Disable on single-line def must not silence the function body."""
    i_am_unused = 42  # [unused-variable]


def multiline_return_body_unused(
) -> None:  # pylint: disable=unused-variable,useless-suppression
    """Disable on closing return annotation must not silence the function body."""
    i_am_unused = 42  # [unused-variable]


def multiline_return_missing_docstring(
) -> None:  # pylint: disable=missing-function-docstring
    return None


def multiline_no_return_missing_docstring(
):  # pylint: disable=missing-function-docstring
    return None


def single_line_missing_docstring():  # pylint: disable=missing-function-docstring
    return None


def multiline_return_unused_arg(
    unused_arg,
) -> None:  # pylint: disable=unused-argument
    """Disable on closing return annotation applies to the signature header."""
    return None


def standalone_pragma_after_docstring():
    """A standalone pragma after the docstring still covers the function body."""
    # pylint: disable=unused-variable
    i_am_unused = 42


def return_annotation_not_colon_line(
    unused_arg,  # pylint: disable=unused-argument
) -> None:
    """Return annotation without a pragma on its colon line is still visited."""
    return None


def multiline_return_annotation(
    arg,
) -> (
    None
):  # pylint: disable=unused-variable,useless-suppression
    """Disable on closing colon after multiline return must not cover body."""
    print(arg)
    i_am_unused = 42  # [unused-variable]


def multiline_return_subscript(
    arg,
) -> dict[
    str,
    int,
]:  # pylint: disable=unused-variable,useless-suppression
    """Disable on closing colon after multiline subscript must not cover body."""
    print(arg)
    i_am_unused = 42  # [unused-variable]


def multiline_return_pragma_inside(
    arg,
) -> dict[
    str,  # pylint: disable=undefined-variable,useless-suppression
    int,
]:
    """Pragma inside multiline return annotation is still handled normally."""
    print(arg)
    return {"a": 1}


def multiline_no_return_args_and_pragma(
    arg1,
    arg2,
    arg3,
    arg4,
    arg5,
    arg6,
):  # pylint: disable=too-many-arguments,too-many-positional-arguments
    """Disable on closing paren suppresses signature-level messages."""
    return (arg1, arg2, arg3, arg4, arg5, arg6)


def multiline_return_args_and_pragma(
    arg1,
    arg2,
    arg3,
    arg4,
    arg5,
    arg6,
) -> tuple:  # pylint: disable=too-many-arguments,too-many-positional-arguments
    """Disable on closing return annotation suppresses signature-level messages."""
    return (arg1, arg2, arg3, arg4, arg5, arg6)
