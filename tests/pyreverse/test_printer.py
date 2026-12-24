# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

from pathlib import Path

import pytest
from astroid import nodes

from pylint.pyreverse.dot_printer import DotPrinter
from pylint.pyreverse.main import Run as PyreverseRun
from pylint.pyreverse.plantuml_printer import PlantUmlPrinter
from pylint.pyreverse.printer import (
    EdgeType,
    Layout,
    NodeProperties,
    NodeType,
    Printer,
)


@pytest.mark.parametrize(
    "layout, printer_class, expected_content, line_index",
    [
        (Layout.TOP_TO_BOTTOM, DotPrinter, "rankdir=TB", -2),
        (Layout.BOTTOM_TO_TOP, DotPrinter, "rankdir=BT", -2),
        (Layout.LEFT_TO_RIGHT, DotPrinter, "rankdir=LR", -2),
        (Layout.RIGHT_TO_LEFT, DotPrinter, "rankdir=RL", -2),
        (Layout.TOP_TO_BOTTOM, PlantUmlPrinter, "top to bottom direction", -1),
        (Layout.LEFT_TO_RIGHT, PlantUmlPrinter, "left to right direction", -1),
    ],
)
def test_explicit_layout(
    layout: Layout, printer_class: type[Printer], expected_content: str, line_index: int
) -> None:
    printer = printer_class(title="unittest", layout=layout)
    assert printer.lines[line_index].strip() == expected_content


@pytest.mark.parametrize(
    "layout, printer_class",
    [(Layout.BOTTOM_TO_TOP, PlantUmlPrinter), (Layout.RIGHT_TO_LEFT, PlantUmlPrinter)],
)
def test_unsupported_layout(layout: Layout, printer_class: type[Printer]) -> None:
    with pytest.raises(ValueError):
        printer_class(title="unittest", layout=layout)


def test_method_arguments_none() -> None:
    func = nodes.FunctionDef(
        name="func",
        lineno=1,
        col_offset=0,
        end_lineno=None,
        end_col_offset=None,
        parent=None,
    )
    args = nodes.Arguments(vararg=None, kwarg=None, parent=func)
    args.args = None
    func.postinit(args, body=None)
    parsed_args = Printer._get_method_arguments(func)
    assert parsed_args == []


class TestPlantUmlPrinter:
    printer = PlantUmlPrinter(title="unittest", layout=Layout.TOP_TO_BOTTOM)

    def test_node_without_properties(self) -> None:
        self.printer.emit_node(name="test", type_=NodeType.CLASS)
        assert self.printer.lines[-2:] == ['class "test" as test {\n', "}\n"]

    @pytest.mark.parametrize(
        "raw_from, raw_to, expected_from, expected_to",
        [
            (
                r"C:\Users\user\git\pkg\file.py.Child",
                r"C:\Users\user\git\pkg\file.py.Base",
                "C__Users_user_git_pkg_file.py.Child",
                "C__Users_user_git_pkg_file.py.Base",
            ),
            (
                "my folder.my-pkg.Child",
                "my folder.my-pkg.Base",
                "my_folder.my_pkg.Child",
                "my_folder.my_pkg.Base",
            ),
            (
                "../my folder/file.py.Child",
                "./my-pkg/file.py.Base",
                "__my_folder_file.py.Child",
                "__my_pkg_file.py.Base",
            ),
        ],
    )
    def test_sanitizes_invalid_alias_characters(
        self,
        raw_from: str,
        raw_to: str,
        expected_from: str,
        expected_to: str,
    ) -> None:
        printer = PlantUmlPrinter(title="unittest")
        printer.emit_node(
            name=raw_from,
            type_=NodeType.CLASS,
            properties=NodeProperties(label="Child"),
        )
        printer.emit_node(
            name=raw_to,
            type_=NodeType.CLASS,
            properties=NodeProperties(label="Base"),
        )
        printer.emit_edge(
            from_node=raw_from,
            to_node=raw_to,
            type_=EdgeType.INHERITS,
        )
        assert f'class "Child" as {expected_from} {{\n' in printer.lines
        assert f'class "Base" as {expected_to} {{\n' in printer.lines
        assert f"{expected_from} --|> {expected_to}\n" in printer.lines

    def test_pyreverse_plantuml_with_non_identifier_package_dir(
        self, tmp_path: Path
    ) -> None:
        pkg = tmp_path / "my folder"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "file1.py").write_text(
            "class Base:\n    pass\n\nclass Command(Base):\n    name: str\n",
            encoding="utf-8",
        )
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        assert PyreverseRun(["-o", "plantuml", "-d", str(out_dir), str(pkg)]).run() == 0
        classes_puml = (out_dir / "classes.plantuml").read_text(encoding="utf-8")
        assert 'class "Base" as my_folder.file1.Base {' in classes_puml
        assert 'class "Command" as my_folder.file1.Command {' in classes_puml
        assert "my_folder.file1.Command --|> my_folder.file1.Base" in classes_puml
