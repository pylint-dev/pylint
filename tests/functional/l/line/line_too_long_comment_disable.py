"""Inline comment disables."""
# pylint: enable=useless-suppression
# +1: [line-too-long]
# AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
# BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB  # pylint: disable=line-too-long
# +1: [line-too-long]
# CCCCCCCCCCCCCCCCCCCCCCCCCCCCCCCC
# DDDDDDDDDDDDDDDDDDDDDDDDDDDDDDDD  # pylint: disable=C0301
# +1: [line-too-long]
# EEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEE
# +1: [line-too-long]
FOO = "12345678901234567890123456"

# FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF  # pylint: disable=line-too-long
# +1: [useless-suppression]
# short  # pylint: disable=line-too-long
# +1: [line-too-long]
# GGGGGGGGGGGGGGGGGGGGGGGGGGGGGGGG


def sample():
    """Function scope."""
    # +1: [line-too-long]
    # HHHHHHHHHHHHHHHHHHHHHHHHHHHH
    # IIIIIIIIIIIIIIIIIIIIIIIIIIII  # pylint: disable=line-too-long,useless-suppression
    # +1: [line-too-long]
    # NNNNNNNNNNNNNNNNNNNNNNNNNNNN
    return 1


# Block pragma still works
# pylint: disable=line-too-long
# KKKKKKKKKKKKKKKKKKKKKKKKKKKKKKKK
# LLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLL
BAR = "12345678901234567890123456"
# pylint: enable=line-too-long

# A reason, pylint: disable=line-too-long
# JJJJJJJJJJJJJJJJJJJJJJJJJJJJJJJJ
BAZ = "12345678901234567890123456"
