"""A pragma on one line of a multi-line import only suppresses that line."""

from typing import (  # [unused-import, unused-import]
    Any,
    Iterator,  # pylint: disable=unused-import
    List as Sequence, Dict,  # pylint: disable=unused-import
    # pylint: disable-next=unused-import
    Optional,
    Tuple as Pair,
)

from collections import (  # pylint: disable=unused-import
    Counter,  # pylint: disable=unused-import  # [useless-suppression]
    deque,
)

# pylint: disable-next=unused-import
from math import (
    pi,
    tau,
)

from . import (  # [unused-import]
    first as second,
    second as third,  # pylint: disable=unused-import
)


def local():
    from os import (  # [unused-import]
        getcwd as cwd,  # pylint: disable=unused-import
        getenv,
        getpid,
    )
    pid = getpid()  # [unused-variable]

# The import ends before the next statement, even after a non-ASCII name.
from example import (  # [unused-import]
    other,
    中文名,); result = 1  # pylint: disable=unused-import

from pathlib import (  # [unused-import]
    Path as Location,  # pylint: disable=unused-import
    PurePath as Location,
)
