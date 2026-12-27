# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests for the empty-comment checker."""

from astroid import nodes

from pylint.extensions.empty_comment import CommentChecker
from pylint.testutils import CheckerTestCase


class TestEmptyComment(CheckerTestCase):
    """Test modules that cannot be represented by a source file."""

    CHECKER_CLASS = CommentChecker

    def test_module_without_source(self) -> None:
        """Skip modules without a source stream."""
        module = nodes.Module("no_source")
        with self.assertNoMessages():
            self.checker.process_module(module)
