"""A # in a string literal starts no comment (#11440).

The pragma that turns line-too-long off, and that is
removed before the line is measured, has to be found
in the real trailing comment.
"""
# pylint: enable=useless-suppression

# The string holds a #, and the line is too long even
# without the pragma, so the suppression is useful.
PATTERN = "xxxxxxxxxxxxxxxx#yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy"  # pylint: disable=line-too-long

# The pragma is looked for in the trailing comment, so one
# inside the string before it does not count.
TEXT = "a # pylint: disable=line-too-long in a string, not a comment"  # [line-too-long]

# A short line with a # in its string does not need it.
# +1: [useless-suppression]
SHORT = "a#b"  # pylint: disable=line-too-long

# The ordinary comment counts toward the limit (#7911).
# +1: [line-too-long]
PLAIN = "a#b"  # Keep this inline comment in the line length.
MUTED = "a#b"  # Keep this inline comment in the line length.  # pylint: disable=line-too-long
# +1: [useless-suppression]
LIMIT = "a#b"  # Keep this inline comment in the line length  # pylint: disable=line-too-long

# Both tool pragmas are excluded from the length.
# +1: [useless-suppression]
TOOL = "this string is just short enough"  # pragma: no cover  # pylint: disable=line-too-long

# An issue reference does not start a separate directive.
# +1: [useless-suppression]
ISSUE = "a#b"  # See discussion of this exception under issue #7911 pylint: disable=line-too-long

# Other Pylint directives do not count toward the limit.
OTHER = "a#b"  # Keep this inline comment in the line length  # pylint: enable=line-too-long
