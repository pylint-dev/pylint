# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Test the primer commands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from _pytest.capture import CaptureFixture
from git import Actor
from git.repo import Repo

from pylint.constants import IS_PYPY
from pylint.reporters.json_reporter import JSONMessage
from pylint.testutils._primer import (
    PackageToLint,
    primer_configuration,
    primer_prepare_command,
)
from pylint.testutils._primer.comparator import PackageDiff, iter_common_keys
from pylint.testutils._primer.package_to_lint import PRIMER_DIRECTORY_PATH
from pylint.testutils._primer.primer import Primer
from pylint.testutils._primer.primer_compare_command import CompareCommand
from pylint.testutils._primer.primer_run_command import RunCommand

HERE = Path(__file__).parent
TEST_DIR_ROOT = HERE.parent.parent
PRIMER_DIRECTORY = TEST_DIR_ROOT / ".pylint_primer_tests/"
PACKAGES_TO_PRIME_PATH = TEST_DIR_ROOT / "primer/packages_to_prime.json"
CASES_PATH = HERE / "cases"

# If you change this, also change DEFAULT_PYTHON in
# ``.github/workflows/primer_comment.yaml``
PRIMER_CURRENT_INTERPRETER = (3, 15)

DEFAULT_ARGS = ["python tests/primer/__main__.py", "compare", "--commit=v2.14.2"]


def _message(message: str, clone_directory: Path) -> JSONMessage:
    path = clone_directory / "example.py"
    return JSONMessage(
        confidence="HIGH",
        type="convention",
        module="example",
        obj="",
        line=1,
        column=0,
        endLine=None,
        endColumn=None,
        path=str(path),
        absolutePath=str(path),
        symbol="missing-docstring",
        message=message,
        messageId="C0114",
    )


@pytest.mark.parametrize("args", [[], ["wrong_command"]])
def test_primer_launch_bad_args(args: list[str], capsys: CaptureFixture) -> None:
    with pytest.raises(SystemExit):
        with patch("sys.argv", ["python tests/primer/__main__.py", *args]):
            Primer(PRIMER_DIRECTORY, PACKAGES_TO_PRIME_PATH).run()
    out, err = capsys.readouterr()
    assert not out
    assert "usage: Pylint Primer" in err


@pytest.mark.parametrize(
    ("args", "command_path"),
    [
        (
            ["prepare", "--read-commit-string"],
            "pylint.testutils._primer.primer.PrepareCommand",
        ),
        (["run", "--type=main"], "pylint.testutils._primer.primer.RunCommand"),
    ],
)
def test_primer_selects_command(args: list[str], command_path: str) -> None:
    with patch(command_path) as command:
        with patch("sys.argv", ["python tests/primer/__main__.py", *args]):
            Primer(PRIMER_DIRECTORY, PACKAGES_TO_PRIME_PATH).run()

    command.assert_called_once()
    command.return_value.run.assert_called_once()


@pytest.mark.parametrize(
    ("batches", "batch_idx", "expected_packages", "expected_suffix"),
    [
        (None, None, ["apple", "banana", "cherry"], "_pr"),
        (2, 0, ["apple", "cherry"], "_pr_batch0.txt"),
        (2, 1, ["banana"], "_pr_batch1.txt"),
    ],
)
def test_run_batches(
    batches: int | None,
    batch_idx: int | None,
    expected_packages: list[str],
    expected_suffix: str,
    tmp_path: Path,
) -> None:
    packages = {
        name: PackageToLint(
            url=f"https://github.com/fruits/{name}",
            branch="main",
            directories=[name],
            commit="abc123",
        )
        for name in ("apple", "banana", "cherry")
    }
    config = argparse.Namespace(
        type="pr", batches=batches, batchIdx=batch_idx, cache=False
    )
    with (
        patch.object(RunCommand, "_lint_package", return_value=([], [])),
        patch("pylint.testutils._primer.primer_run_command.Repo") as repo,
    ):
        repo.return_value.__enter__.return_value.head.object.hexsha = "abc123"
        RunCommand(tmp_path, packages, config).run()
    version = f"{sys.version_info[0]}.{sys.version_info[1]}"
    (output,) = tmp_path.iterdir()
    assert output.name == f"output_{version}{expected_suffix}"
    assert json.loads(output.read_text(encoding="utf-8")) == {
        name: {"commit": "abc123", "messages": []} for name in expected_packages
    }


def test_output_of_main_is_next_to_the_clones(tmp_path: Path) -> None:
    config = argparse.Namespace(type="main", batches=None, batchIdx=None)
    output_path = RunCommand(tmp_path, {}, config).output_path
    assert output_path.parent == PRIMER_DIRECTORY_PATH.resolve()


def test_truncated_compare_stops_iterating_packages() -> None:
    max_comment_length = 500
    packages = {
        name: PackageToLint(
            url=f"https://github.com/example/{name}",
            branch="main",
            directories=["."],
            commit="main",
        )
        for name in ("first", "second")
    }
    comparator = [
        PackageDiff(
            package="first",
            missing={"commit": "main", "messages": []},
            new={
                "commit": "pr",
                "messages": [_message("x" * 300, packages["first"].clone_directory)],
            },
            changed=[],
        ),
        PackageDiff(
            package="second",
            missing={"commit": "main", "messages": []},
            new={
                "commit": "pr",
                "messages": [
                    _message("should be skipped", packages["second"].clone_directory)
                ],
            },
            changed=[],
        ),
    ]
    command = CompareCommand(
        PRIMER_DIRECTORY, packages, argparse.Namespace(commit="deadbeef")
    )

    with patch(
        "pylint.testutils._primer.primer_compare_command.MAX_GITHUB_COMMENT_LENGTH",
        max_comment_length,
    ):
        comment = command._create_comment(comparator)  # type: ignore[arg-type]

    assert "first" in comment
    assert "second" not in comment
    assert "This comment was truncated" in comment
    assert len(comment) < max_comment_length


@pytest.mark.skipif(
    sys.platform != "linux"
    or sys.version_info[:2] != PRIMER_CURRENT_INTERPRETER
    or IS_PYPY,
    reason=(
        "Primers are internal and will always be run for only one interpreter (currently"
        f" {PRIMER_CURRENT_INTERPRETER}, on linux)"
    ),
)
class TestPrimer:
    @pytest.mark.parametrize(
        "directory",
        [
            pytest.param(p, id=str(p.relative_to(CASES_PATH)))
            for p in CASES_PATH.iterdir()
            if p.is_dir()
        ],
    )
    def test_compare(self, directory: Path, tmp_path: Path) -> None:
        """Test for the standard case.

        Directory in 'cases/' with 'main.json', 'pr.json' and 'expected.txt'.
        """
        self.__assert_expected(tmp_path, directory)

    def test_compare_batched(self, tmp_path: Path) -> None:
        fixture = HERE / "batched_cases"
        self.__assert_expected(
            tmp_path,
            fixture,
            fixture / "main_BATCHIDX.json",
            fixture / "pr_BATCHIDX.json",
            batches=2,
        )

    def test_truncated_compare(self, tmp_path: Path) -> None:
        """Test for the truncation of comments that are too long."""
        max_comment_length = 525
        directory = CASES_PATH / "message_changed"
        with patch(
            "pylint.testutils._primer.primer_compare_command.MAX_GITHUB_COMMENT_LENGTH",
            max_comment_length,
        ):
            content = self.__assert_expected(
                tmp_path, directory, expected_file=directory / "expected_truncated.txt"
            )
        assert len(content) < max_comment_length

    def test_truncated_compare_stops_iterating_packages(self, tmp_path: Path) -> None:
        """Once the comment exceeds MAX, further packages should be skipped."""
        max_comment_length = 500
        directory = CASES_PATH / "multi_package"
        with patch(
            "pylint.testutils._primer.primer_compare_command.MAX_GITHUB_COMMENT_LENGTH",
            max_comment_length,
        ):
            content = self.__assert_expected(
                tmp_path,
                directory,
                expected_file=directory / "expected_truncated_break.txt",
            )
        # Only the first package made it in; the second was skipped by the break.
        assert "astroid" in content
        assert "astropy" not in content
        assert len(content) < max_comment_length

    def test_truncated_compare_in_details(self, tmp_path: Path) -> None:
        """Test for the truncation of comments that are too long inside details."""
        max_comment_length = 420
        directory = CASES_PATH / "message_changed"
        with patch(
            "pylint.testutils._primer.primer_compare_command.MAX_GITHUB_COMMENT_LENGTH",
            max_comment_length,
        ):
            content = self.__assert_expected(
                tmp_path,
                directory,
                expected_file=directory / "expected_truncated_in_details.txt",
            )
        assert len(content) < max_comment_length

    def test_truncate_falls_back_when_no_line_break(self) -> None:
        """When the pre-limit prefix has no line break, cut inside the line."""
        max_comment_length = 200
        config = argparse.Namespace(commit="v2.14.2")
        command = CompareCommand(PRIMER_DIRECTORY, {}, config)
        spaceless = "x" * 500
        with patch(
            "pylint.testutils._primer.primer_compare_command.MAX_GITHUB_COMMENT_LENGTH",
            max_comment_length,
        ):
            truncated = command._truncate_comment(spaceless)
        assert "..." in truncated
        assert len(truncated) < max_comment_length

    @staticmethod
    def __assert_expected(
        primer_directory: Path,
        directory: Path,
        main: Path | None = None,
        pr: Path | None = None,
        expected_file: Path | None = None,
        batches: int = 0,
    ) -> str:
        if main is None:
            main = directory / "main.json"
        if pr is None:
            pr = directory / "pr.json"
        if expected_file is None:
            expected_file = directory / "expected.txt"
        new_argv = [*DEFAULT_ARGS, f"--base-file={main}", f"--new-file={pr}"]
        if batches:
            new_argv.append(f"--batches={batches}")
        # Each test writes its comment.txt to its own directory, so that tests
        # running at the same time (pytest -n) don't read each other's.
        with patch("sys.argv", new_argv):
            Primer(primer_directory, PACKAGES_TO_PRIME_PATH).run()
        with open(primer_directory / "comment.txt", encoding="utf8") as f:
            content = f.read()
        with open(expected_file, encoding="utf8") as f:
            expected = f.read()
        # rstrip so the expected.txt can end with a newline
        assert content == expected.rstrip("\n")
        return content


def test_iter_common_keys_skips_added_and_removed() -> None:
    base = {"kept": {"commit": "aaa"}, "removed": {"commit": "aaa"}}
    new = {"kept": {"commit": "aaa"}, "added": {"commit": "aaa"}}
    assert list(iter_common_keys(base, new)) == ["kept"]
    assert not list(iter_common_keys({}, {}))


def test_prepare_uses_pinned_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cache key must match the clones even if a branch advances (#9219)."""
    monkeypatch.chdir(tmp_path)
    author = Actor("Cat", "cat@example.com")
    packages = {}
    for name in ("pear", "apple"):
        path = tmp_path / "upstream" / name
        with Repo.init(path) as repo:
            pin = repo.index.commit(name, author=author, committer=author)
            packages[name] = PackageToLint(
                url=path.as_posix(),
                branch=repo.active_branch.name,
                directories=["."],
                commit=pin.hexsha,
            )
            repo.index.commit("Ahead of the pin", author=author, committer=author)

    parser = primer_configuration.get_argument_parser("primer", with_batches=True)

    def prepare(option: str) -> str:
        output = tmp_path / option
        output.mkdir()
        config = parser.parse_args(["prepare", option])
        primer_prepare_command.PrepareCommand(output, packages, config).run()
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        return (output / f"commit_string_{version}.txt").read_text(encoding="utf-8")

    expected = f"{packages['pear'].commit[:8]}_{packages['apple'].commit[:8]}_"
    assert prepare("--make-commit-string") == expected
    with Repo(packages["pear"].url) as repo:
        repo.index.commit("Move the branch again", author=author, committer=author)
    assert prepare("--clone") == expected
    for package in packages.values():
        with Repo(package.clone_directory) as clone:
            assert clone.head.commit.hexsha == package.commit
