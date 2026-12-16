"""Configured package roots allow private imports in multi-root projects."""
# pylint: disable=unused-import, import-error, no-name-in-module, reimported, ungrouped-imports
# pylint: disable=wrong-import-order, relative-beyond-top-level

from p1 import _Dummy
from p1.subpackage import _Dummy
from p2 import _Dummy
from _internal import PublicName
from _internal.subpackage import _Dummy

# Unrelated packages and partial name matches remain external.
from external import _Dummy  # [import-private-name]
from p10 import _Dummy  # [import-private-name]
from _external import PublicName  # [import-private-name]

# Relative imports and the existing directory check are still accepted.
from . import _Dummy
from .subpackage import _Dummy
from private_import import _Dummy
