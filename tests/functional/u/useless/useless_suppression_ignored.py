"""Tests for the ignored-useless-suppressions option."""
# pylint: enable=useless-suppression

FROM_SYMBOL = 1  # pylint: disable=line-too-long
FROM_MSGID = 1  # pylint: disable=eval-used
NOT_IGNORED = 1  # pylint: disable=exec-used  # [useless-suppression]
