# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import argparse
import configparser
import shlex
from pathlib import Path
from typing import NamedTuple, TypedDict

from pylint.pyreverse.main import DEFAULT_COLOR_PALETTE


# This class could and should be replaced with a simple dataclass when support for Python < 3.7 is dropped.
# A NamedTuple is not possible as some tests need to modify attributes during the test.
class PyreverseConfig(
    argparse.Namespace
):  # pylint: disable=too-many-instance-attributes, too-many-arguments
    """Holds the configuration options for Pyreverse.

    The default values correspond to the defaults of the options' parser.
    """

    # pylint: disable=too-many-locals
    def __init__(
        self,
        *,
        mode: str = "PUB_ONLY",
        classes: list[str] | None = None,
        show_ancestors: int | None = None,
        all_ancestors: bool | None = None,
        show_associated: int | None = None,
        all_associated: bool | None = None,
        no_standalone: bool = False,
        show_builtin: bool = False,
        show_stdlib: bool = False,
        module_names: bool | None = None,
        only_classnames: bool = False,
        no_signatures: bool = False,
        output_format: str = "dot",
        colorized: bool = False,
        max_color_depth: int = 2,
        max_depth: int | None = None,
        color_palette: tuple[str, ...] = DEFAULT_COLOR_PALETTE,
        ignore_list: tuple[str, ...] = (),
        project: str = "",
        output_directory: str = "",
    ) -> None:
        super().__init__()
        self.mode = mode
        if classes:
            self.classes = classes
        else:
            self.classes = []
        self.show_ancestors = show_ancestors
        self.all_ancestors = all_ancestors
        self.show_associated = show_associated
        self.all_associated = all_associated
        self.no_standalone = no_standalone
        self.show_builtin = show_builtin
        self.show_stdlib = show_stdlib
        self.module_names = module_names
        self.only_classnames = only_classnames
        self.no_signatures = no_signatures
        self.output_format = output_format
        self.colorized = colorized
        self.max_depth = max_depth
        self.max_color_depth = max_color_depth
        self.color_palette = color_palette
        self.ignore_list = ignore_list
        self.project = project
        self.output_directory = output_directory

    # pylint: enable=too-many-locals


class TestFileOptions(TypedDict):
    source_roots: list[str]
    output_formats: list[str]
    command_line_args: list[str]
    diagram_type: str
    marker: str
    reason: str


class FunctionalPyreverseTestfile(NamedTuple):
    """Named tuple containing a test's config file, source path, and options."""

    config_file: Path
    source: Path
    options: TestFileOptions


def get_functional_test_files(
    root_directory: Path,
) -> list[FunctionalPyreverseTestfile]:
    """Get all functional tests from the given directory.

    Each ``.rc`` file defines one test. Its ``source`` option names the input file
    or directory and defaults to the Python file with the same base name.
    """
    return [_read_test(path) for path in sorted(root_directory.rglob("*.rc"))]


def _read_test(config_file: Path) -> FunctionalPyreverseTestfile:
    config = configparser.ConfigParser()
    with config_file.open(encoding="utf-8") as file:
        config.read_file(file)
    source = config_file.parent / config.get(
        "testoptions", "source", fallback=f"{config_file.stem}.py"
    )
    if not source.exists():
        raise FileNotFoundError(
            f"Test source {source} of {config_file} does not exist."
        )
    source_roots = config.get("testoptions", "source_roots", fallback=None)
    marker = config.get("testoptions", "marker", fallback="").strip()
    reason = config.get("testoptions", "reason", fallback="").strip()
    if marker not in ("", "xfail", "skip"):
        raise ValueError(
            f"Unsupported test marker {marker!r} in {config_file}: "
            "expected 'xfail', 'skip', or an empty value."
        )
    if marker and not reason:
        raise ValueError(
            f"Test marker {marker!r} in {config_file} requires a non-empty reason."
        )
    options: TestFileOptions = {
        "source_roots": source_roots.split(",") if source_roots else [],
        "output_formats": config.get(
            "testoptions", "output_formats", fallback="mmd"
        ).split(","),
        "command_line_args": shlex.split(
            config.get("testoptions", "command_line_args", fallback="")
        ),
        "diagram_type": config.get("testoptions", "diagram_type", fallback="classes"),
        "marker": marker,
        "reason": reason,
    }
    return FunctionalPyreverseTestfile(
        config_file=config_file, source=source, options=options
    )
