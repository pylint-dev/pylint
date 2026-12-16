# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests the package comparison logic for private imports."""

from unittest.mock import MagicMock, patch

import astroid
import pytest

from pylint.extensions import private_import
from pylint.interfaces import HIGH
from pylint.testutils import CheckerTestCase, MessageTest


class TestPrivateImport(CheckerTestCase):
    """Private imports are internal only within the same top-level package."""

    CHECKER_CLASS = private_import.PrivateImportChecker

    @patch("pathlib.Path.parent")
    def test_internal_module(self, parent: MagicMock) -> None:
        parent.parts = ("", "dir", "module")
        import_from = astroid.extract_node("""from module import _file""")

        with self.assertNoMessages():
            self.checker.visit_importfrom(import_from)

    @patch("pathlib.Path.parent")
    def test_external_module_nested(self, parent: MagicMock) -> None:
        parent.parts = ("", "dir", "module", "module_files", "util")

        import_from = astroid.extract_node("""from module import _file""")

        with self.assertNoMessages():
            self.checker.visit_importfrom(import_from)

    @patch("pathlib.Path.parent")
    def test_external_module_dot_import(self, parent: MagicMock) -> None:
        parent.parts = ("", "dir", "outer", "inner", "module_files", "util")

        import_from = astroid.extract_node("""from outer.inner import _file""")

        with self.assertNoMessages():
            self.checker.visit_importfrom(import_from)

    @patch("pathlib.Path.parent")
    def test_external_module_dot_import_outer_only(self, parent: MagicMock) -> None:
        parent.parts = ("", "dir", "outer", "extensions")

        import_from = astroid.extract_node("""from outer.inner import _file""")

        with self.assertNoMessages():
            self.checker.visit_importfrom(import_from)

    @patch("pathlib.Path.parent")
    def test_external_module(self, parent: MagicMock) -> None:
        parent.parts = ("", "dir", "other")

        import_from = astroid.extract_node("""from module import _file""")

        msg = MessageTest(
            msg_id="import-private-name",
            node=import_from,
            line=1,
            col_offset=0,
            end_line=1,
            end_col_offset=24,
            args=("object", "_file"),
            confidence=HIGH,
        )
        with self.assertAddsMessages(msg):
            self.checker.visit_importfrom(import_from)

    @pytest.mark.parametrize(
        "imported_module", ["p1", "p1.subpackage", "_internal", "_internal.subpackage"]
    )
    def test_configured_internal_package(self, imported_module: str) -> None:
        """Configured package roots allow private imports across a multi-root project."""
        self.linter.set_option("private-import-internal-packages", "p1,p2,_internal")
        module = astroid.parse(
            f"from {imported_module} import _Dummy",
            module_name="p2",
            path="project/p2/__init__.py",
        )

        with self.assertNoMessages():
            self.checker.visit_importfrom(module.body[0])

    @pytest.mark.parametrize(
        "internal_packages, imported_module",
        [
            ("", "p1"),
            ("p2", "p1"),
            ("p1,p2", "p10"),
            ("p1,p2", "p10.subpackage"),
            ("p1,p2", "external"),
            ("p1.subpackage", "p1"),
        ],
    )
    def test_unconfigured_external_package(
        self, internal_packages: str, imported_module: str
    ) -> None:
        """Only exact top-level package names in the option are accepted."""
        self.linter.set_option("private-import-internal-packages", internal_packages)
        module = astroid.parse(
            f"from {imported_module} import _Dummy",
            module_name="p2",
            path="project/p2/__init__.py",
        )
        import_from = module.body[0]
        msg = MessageTest(
            msg_id="import-private-name",
            node=import_from,
            args=("object", "_Dummy"),
            confidence=HIGH,
        )
        with self.assertAddsMessages(msg, ignore_position=True):
            self.checker.visit_importfrom(import_from)

    def test_type_annotations_are_collected_per_module(self) -> None:
        """The result for one module must not depend on the modules checked before it.

        https://github.com/pylint-dev/pylint/issues/11466
        """
        other = astroid.parse(
            "from pathlib import Path\nDIRECTORY = Path('.')\n", path="other.py"
        )
        annotated = astroid.parse(
            """
from _external_private.types import PublicType

def get_type() -> PublicType:
    raise NotImplementedError
""",
            path="annotated.py",
        )
        runtime = astroid.parse(
            "from _external_private.types import PublicType\nVALUE = PublicType()\n",
            path="runtime.py",
        )

        with self.assertNoMessages():
            self.walk(other)
            self.walk(annotated)

        msg = MessageTest(
            msg_id="import-private-name",
            node=runtime.body[0],
            line=1,
            col_offset=0,
            end_line=1,
            end_col_offset=46,
            args=("module", "_external_private.types"),
            confidence=HIGH,
        )
        with self.assertAddsMessages(msg):
            self.walk(runtime)
