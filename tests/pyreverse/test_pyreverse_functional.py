# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt
import os
from collections.abc import Iterator
from pathlib import Path

import astroid
import pytest

from pylint.pyreverse.main import Run
from pylint.testutils.pyreverse import (
    FunctionalPyreverseTestfile,
    get_functional_test_files,
)

FUNCTIONAL_DIR = Path(__file__).parent / "functional"


@pytest.fixture(autouse=True)
def isolated_astroid_cache() -> Iterator[None]:
    """Clear the astroid cache before and after each functional test."""
    astroid.MANAGER.clear_cache()
    yield
    astroid.MANAGER.clear_cache()


def _test_marks(marker: str, reason: str) -> tuple[pytest.MarkDecorator, ...]:
    if not marker:
        return ()
    if marker == "xfail":
        return (pytest.mark.xfail(reason=reason, strict=True, raises=AssertionError),)
    return (pytest.mark.skip(reason=reason),)


@pytest.mark.parametrize(
    "testfile",
    [
        pytest.param(
            testfile,
            # Base names can repeat across directories, so use the relative path.
            id=testfile.config_file.relative_to(FUNCTIONAL_DIR)
            .with_suffix("")
            .as_posix(),
            marks=_test_marks(testfile.options["marker"], testfile.options["reason"]),
        )
        for testfile in get_functional_test_files(FUNCTIONAL_DIR)
    ],
)
def test_diagrams(testfile: FunctionalPyreverseTestfile, tmp_path: Path) -> None:
    input_source = testfile.source
    config_directory = testfile.config_file.parent
    # Pyreverse expects __init__.py when given a directory. Pass namespace
    # package files explicitly without changing the package's structure.
    input_sources = (
        sorted(input_source.rglob("*.py"))
        if input_source.is_dir() and not (input_source / "__init__.py").is_file()
        else [input_source]
    )
    if testfile.options["source_roots"]:
        source_roots = ",".join(
            [
                os.path.realpath(
                    os.path.expanduser(os.path.join(config_directory, source_root))
                )
                for source_root in testfile.options["source_roots"]
            ]
        )
    else:
        source_roots = ""
    for output_format in testfile.options["output_formats"]:
        args = ["-o", f"{output_format}", "-d", str(tmp_path)]
        if source_roots:
            args += ["--source-roots", source_roots]
        args.extend(testfile.options["command_line_args"])
        args += [str(source) for source in input_sources]
        exit_code = Run(args).run()
        assert exit_code == 0
        expected_output = testfile.config_file.with_suffix(f".{output_format}")
        diagram_type = testfile.options["diagram_type"]
        assert expected_output.read_text(encoding="utf8") == (
            tmp_path / f"{diagram_type}.{output_format}"
        ).read_text(encoding="utf8")
