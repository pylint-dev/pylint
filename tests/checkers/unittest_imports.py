# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Unit tests for the imports checker."""

import os
from pathlib import Path
from unittest.mock import patch

import astroid
from pytest import CaptureFixture, MonkeyPatch

from pylint.checkers import imports
from pylint.interfaces import HIGH, UNDEFINED
from pylint.lint import augmented_sys_path, discover_package_path
from pylint.testutils import CheckerTestCase, MessageTest
from pylint.testutils._run import _Run as Run

REGR_DATA = os.path.join(os.path.dirname(__file__), "..", "regrtest_data", "")


class TestImportsChecker(CheckerTestCase):
    CHECKER_CLASS = imports.ImportsChecker

    def test_relative_beyond_top_level(self) -> None:
        module = astroid.MANAGER.ast_from_module_name("beyond_top", REGR_DATA)
        import_from = module.body[0]

        msg = MessageTest(
            msg_id="relative-beyond-top-level",
            node=import_from,
            line=1,
            col_offset=0,
            end_line=1,
            end_col_offset=25,
        )
        with self.assertAddsMessages(msg):
            self.checker.visit_importfrom(import_from)
        with self.assertNoMessages():
            self.checker.visit_importfrom(module.body[1])
        with self.assertNoMessages():
            self.checker.visit_importfrom(module.body[2].body[0])

    @staticmethod
    def test_relative_beyond_top_level_two(capsys: CaptureFixture[str]) -> None:
        Run(
            [
                f"{os.path.join(REGR_DATA, 'beyond_top_two')}",
                "-d all",
                "-e relative-beyond-top-level",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()

        top_level_function = os.path.join(
            REGR_DATA, "beyond_top_two/namespace_package/top_level_function.py"
        )
        Run(
            [top_level_function, "-d all", "-e relative-beyond-top-level"],
            exit=False,
        )
        output2, errors2 = capsys.readouterr()

        assert len(output.split("\n")) == 5
        assert len(output2.split("\n")) == 5
        assert errors == errors2

    @staticmethod
    def test_relative_beyond_top_level_three(capsys: CaptureFixture[str]) -> None:
        Run(
            [
                f"{os.path.join(REGR_DATA, 'beyond_top_three/a.py')}",
                "-d all",
                "-e relative-beyond-top-level",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()
        assert len(output.split("\n")) == 5
        assert errors == ""

    @staticmethod
    def test_relative_beyond_top_level_four(capsys: CaptureFixture[str]) -> None:
        Run(
            [
                f"{os.path.join(REGR_DATA, 'beyond_top_four/module')}",
                "-d missing-docstring,unused-import",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()
        assert len(output.split("\n")) == 5
        assert errors == ""

    def test_wildcard_import_init(self) -> None:
        context_file = os.path.join(REGR_DATA, "dummy_wildcard.py")

        with augmented_sys_path([discover_package_path(context_file, [])]):
            module = astroid.MANAGER.ast_from_module_name("init_wildcard", context_file)
            import_from = module.body[0]

            with self.assertNoMessages():
                self.checker.visit_importfrom(import_from)

    def test_wildcard_import_non_init(self) -> None:
        context_file = os.path.join(REGR_DATA, "dummy_wildcard.py")

        with augmented_sys_path([discover_package_path(context_file, [])]):
            module = astroid.MANAGER.ast_from_module_name("wildcard", context_file)
            import_from = module.body[0]
            msg = MessageTest(
                msg_id="wildcard-import",
                node=import_from,
                args="empty",
                confidence=UNDEFINED,
                line=1,
                col_offset=0,
                end_line=1,
                end_col_offset=19,
            )
            with self.assertAddsMessages(msg):
                self.checker.visit_importfrom(import_from)

    def test_shadowed_submodule_import(self) -> None:
        context_file = os.path.join(REGR_DATA, "shadowed_submodule", "package")

        with augmented_sys_path([os.path.dirname(context_file)]):
            module = astroid.MANAGER.ast_from_module_name("package", context_file)
            nodes = module.body
            # ``from . import helper`` and ``from .helper import other as renamed``
            for node in nodes[:2]:
                with self.assertNoMessages():
                    self.checker.visit_importfrom(node)
            # ``from .helper import send as helper_send``: no submodule called that
            with self.assertNoMessages():
                self.checker.visit_importfrom(nodes[2])
            # ``from .other import *``
            with self.assertNoMessages():
                self.checker.visit_importfrom(nodes[3])
            for node, name in zip(nodes[4:6], ("other", "send")):
                msg = MessageTest(
                    msg_id="shadowed-submodule-import",
                    node=node,
                    args=(name, f"package.{name}"),
                    confidence=HIGH,
                    line=node.lineno,
                    col_offset=0,
                    end_line=node.lineno,
                    end_col_offset=node.end_col_offset,
                )
                with self.assertAddsMessages(msg):
                    self.checker.visit_importfrom(node)
            # ``from .sibling import send as sibling`` shadows ``package.sibling``
            sibling = nodes[6]
            msg = MessageTest(
                msg_id="shadowed-submodule-import",
                node=sibling,
                args=("sibling", "package.sibling"),
                confidence=HIGH,
                line=7,
                col_offset=0,
                end_line=7,
                end_col_offset=sibling.end_col_offset,
            )
            with self.assertAddsMessages(msg):
                self.checker.visit_importfrom(sibling)
            # absolute import of a submodule through its full name
            absolute = nodes[7]
            msg = MessageTest(
                msg_id="shadowed-submodule-import",
                node=absolute,
                args=("fetch", "package.fetch"),
                confidence=HIGH,
                line=8,
                col_offset=0,
                end_line=8,
                end_col_offset=absolute.end_col_offset,
            )
            with self.assertAddsMessages(msg):
                self.checker.visit_importfrom(absolute)

    def test_shadowed_submodule_import_non_init(self) -> None:
        context_file = os.path.join(REGR_DATA, "shadowed_submodule", "package")

        with augmented_sys_path([os.path.dirname(context_file)]):
            module = astroid.MANAGER.ast_from_module_name(
                "package.not_init", context_file
            )
            with self.assertNoMessages():
                self.checker.visit_importfrom(module.body[0])

    def test_shadowed_submodule_import_name_not_a_sibling_file(self) -> None:
        """A name that resolves to a module only through case-folding is not reported.

        On a case-insensitive file system ``PyLinter`` resolves to ``pylinter.py``,
        so the directory listing is what tells the two apart.
        """
        context_file = os.path.join(REGR_DATA, "shadowed_submodule", "package")

        with augmented_sys_path([os.path.dirname(context_file)]):
            module = astroid.MANAGER.ast_from_module_name("package", context_file)
            # ``from .other import other`` would shadow ``package.other``
            with patch.object(Path, "iterdir", return_value=iter(())):
                with self.assertNoMessages():
                    self.checker.visit_importfrom(module.body[4])

    @staticmethod
    def test_preferred_module(capsys: CaptureFixture[str]) -> None:
        """Tests preferred-module configuration option."""
        # test preferred-modules case with base module import
        Run(
            [
                f"{os.path.join(REGR_DATA, 'preferred_module/unpreferred_module.py')}",
                "-d all",
                "-e preferred-module",
                # prefer sys instead of os (for triggering test)
                "--preferred-modules=os:sys",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()

        # assert that we saw preferred-modules triggered
        assert "Prefer importing 'sys' instead of 'os'" in output
        # assert there were no errors
        assert len(errors) == 0

        # test preferred-modules trigger case with submodules
        Run(
            [
                f"{os.path.join(REGR_DATA, 'preferred_module/unpreferred_submodule.py')}",
                "-d all",
                "-e preferred-module",
                # prefer os.path instead of pathlib (for triggering test)
                "--preferred-modules=os.path:pathlib",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()

        # assert that we saw preferred-modules triggered
        assert "Prefer importing 'pathlib' instead of 'os.path'" in output
        # assert there were no errors
        assert len(errors) == 0

        # test preferred-modules ignore case with submodules
        Run(
            [
                f"{os.path.join(REGR_DATA, 'preferred_module/unpreferred_submodule.py')}",
                "-d all",
                "-e preferred-module",
                # prefer pathlib instead of os.stat (for untriggered test)
                "--preferred-modules=os.stat:pathlib",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()

        # assert that we didn't see preferred-modules triggered
        assert "Your code has been rated at 10.00/10" in output
        # assert there were no errors
        assert len(errors) == 0

        # test preferred-modules base module for implemented submodule (from ... import)
        Run(
            [
                f"{os.path.join(REGR_DATA, 'preferred_module/unpreferred_submodule.py')}",
                "-d all",
                "-e preferred-module",
                # prefer pathlib instead of os (for triggering test)
                "--preferred-modules=os:pathlib",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()

        # assert that we saw preferred-modules triggered with base module
        assert "Prefer importing 'pathlib' instead of 'os'" in output
        # assert there were no errors
        assert len(errors) == 0

        # Test for challenges with preferred modules indefinite matches
        Run(
            [
                f"{os.path.join(REGR_DATA, 'preferred_module/unpreferred_submodule.py')}",
                "-d all",
                "-e preferred-module",
                # prefer pathlib instead of random (testing to avoid regression)
                # pathlib shouldn't match with path, which is in the test file
                "--preferred-modules=random:pathlib",
            ],
            exit=False,
        )
        _, errors = capsys.readouterr()

        # Assert there were no errors
        assert len(errors) == 0

    @staticmethod
    def test_allow_reexport_package(capsys: CaptureFixture[str]) -> None:
        """Test --allow-reexport-from-package option."""
        # Option disabled - useless-import-alias should always be emitted
        Run(
            [
                f"{os.path.join(REGR_DATA, 'allow_reexport')}",
                "--allow-reexport-from-package=no",
                "-sn",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()
        assert len(output.split("\n")) == 7, f"Expected 7 line breaks in:{output}"
        assert (
            "__init__.py:1:0: C0414: Import alias does not rename original package (useless-import-alias)"
            in output
        )
        assert (
            "file.py:2:0: C0414: Import alias does not rename original package (useless-import-alias)"
            in output
        )
        assert len(errors) == 0

        # Option enabled - useless-import-alias should only be emitted for 'file.py'
        Run(
            [
                f"{os.path.join(REGR_DATA, 'allow_reexport')}",
                "--allow-reexport-from-package=yes",
                "--disable=missing-module-docstring",
                "-sn",
            ],
            exit=False,
        )
        output, errors = capsys.readouterr()
        assert len(output.split("\n")) == 3
        assert "__init__.py" not in output
        assert (
            "file.py:2:0: C0414: Import alias does not rename original package (useless-import-alias)"
            in output
        )
        assert len(errors) == 0

    @staticmethod
    def test_cyclic_import_class_named_like_module(
        capsys: CaptureFixture[str], monkeypatch: MonkeyPatch
    ) -> None:
        """``from module1 import Base`` imports the package, not ``module1/base.py``.

        On a case-insensitive file system such as macOS's, ``os.path.isfile`` also
        finds ``module1/Base.py``. Simulate that, so the cycle between ``module1``
        and ``module1.derived`` is checked on every platform.
        Regression test for https://github.com/pylint-dev/pylint/issues/9168
        """
        real_isfile = os.path.isfile

        def case_insensitive_isfile(path: str | os.PathLike[str]) -> bool:
            directory, name = os.path.split(path)
            try:
                entries = os.listdir(directory or ".")
            except OSError:
                return False
            return any(
                entry.lower() == name.lower()
                and real_isfile(os.path.join(directory, entry))
                for entry in entries
            )

        monkeypatch.setattr(os.path, "isfile", case_insensitive_isfile)
        astroid.MANAGER.clear_cache()
        try:
            Run(
                [
                    os.path.join(
                        REGR_DATA, "cyclic_import_class_named_like_module", "module1"
                    ),
                    "--disable=all",
                    "--enable=cyclic-import",
                    "-sn",
                ],
                exit=False,
            )
        finally:
            astroid.MANAGER.clear_cache()
        output, errors = capsys.readouterr()
        assert "Cyclic import (module1 -> module1.derived)" in output
        assert errors == ""
