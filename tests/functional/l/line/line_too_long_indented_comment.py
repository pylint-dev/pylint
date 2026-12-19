"""Test the length of lines that are only a comment.

The text in front of a pragma counts for the line length.
"""
# pylint: enable=useless-suppression


def too_long_without_pragma():
    """The suppression is useful."""
    # This comment is too long, even without its trailing pragma.  # pylint: disable=line-too-long
    return 1


def other_pragma():
    """The pragma is for another message."""
    # +1: [line-too-long]
    # This comment is too long, even without its trailing pragma.  # pylint: disable=invalid-name
    Name = 1
    return Name


def short_without_pragma():
    """The suppression is useless."""
    # +1: [useless-suppression]
    # This comment isn't too long.  # pylint: disable=line-too-long
    return 1


# This comment is too long and it isn't indented, so it always worked.  # pylint: disable=line-too-long
