# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests the package comparison logic for private imports."""

import astroid
import pytest

from pylint.extensions import private_import
from pylint.interfaces import HIGH
from pylint.testutils import CheckerTestCase, MessageTest


class TestPrivateImport(CheckerTestCase):
    """Private imports are internal only within the same top-level package."""

    CHECKER_CLASS = private_import.PrivateImportChecker

    @pytest.mark.parametrize(
        "module_name, imported_module",
        [
            ("module", "module"),
            ("module.module_files.util", "module"),
            ("outer.inner.module_files.util", "outer.inner"),
            ("outer.extensions", "outer.inner"),
        ],
    )
    def test_internal_module(self, module_name: str, imported_module: str) -> None:
        import_from = astroid.extract_node(
            f"from {imported_module} import _file", module_name=module_name
        )

        with self.assertNoMessages():
            self.checker.visit_importfrom(import_from)

    def test_external_module(self) -> None:
        import_from = astroid.extract_node(
            "from module import _file", module_name="other"
        )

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
