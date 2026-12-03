# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

# Pytest fixtures work like this by design
# pylint: disable=redefined-outer-name

import json
import sys
from pathlib import Path

import pytest

from pylint.constants import PYLINT_HOME, get_pylint_home
from pylint.lint import Run
from pylint.lint.caching import _get_pdata_path, load_results, save_results
from pylint.utils import LinterStats
from pylint.utils.linterstats import BadNames

PYLINT_HOME_PATH = Path(PYLINT_HOME)


@pytest.mark.parametrize(
    "path,recur,pylint_home,expected",
    [
        ["", 1, PYLINT_HOME_PATH, PYLINT_HOME_PATH / "_1.stats"],
        ["", 2, PYLINT_HOME_PATH, PYLINT_HOME_PATH / "_2.stats"],
        ["a/path", 42, PYLINT_HOME_PATH, PYLINT_HOME_PATH / "a_path_42.stats"],
    ],
)
def test__get_pdata_path(
    path: str, recur: int, pylint_home: Path, expected: Path
) -> None:
    assert _get_pdata_path(Path(path), recur, pylint_home) == expected


@pytest.mark.skipif(sys.platform == "win32", reason="Path type of *nix")
@pytest.mark.parametrize(
    "path,recur,pylint_home,expected",
    [
        [
            "/workspace/MyDir/test.py",
            1,
            Path("/root/.cache/pylint"),
            Path("/root/.cache/pylint") / "__workspace_MyDir_test.py_1.stats",
        ],
        [
            "/workspace/MyDir/test.py",
            1,
            Path("//host/computer/.cache"),
            Path("//host/computer/.cache") / "__workspace_MyDir_test.py_1.stats",
        ],
    ],
)
def test__get_pdata_path_nix(
    path: str, recur: int, pylint_home: Path, expected: Path
) -> None:
    """test__get_pdata_path but specifically for *nix system paths."""
    assert _get_pdata_path(Path(path), recur, pylint_home) == expected


@pytest.mark.skipif(sys.platform != "win32", reason="Path type of windows")
@pytest.mark.parametrize(
    "path,recur,pylint_home,expected",
    [
        [
            "D:\\MyDir\\test.py",
            1,
            Path("C:\\Users\\MyPylintHome"),
            Path("C:\\Users\\MyPylintHome") / "D___MyDir_test.py_1.stats",
        ],
        [
            "C:\\MyDir\\test.py",
            1,
            Path("C:\\Users\\MyPylintHome"),
            Path("C:\\Users\\MyPylintHome") / "C___MyDir_test.py_1.stats",
        ],
    ],
)
def test__get_pdata_path_windows(
    path: str, recur: int, pylint_home: Path, expected: Path
) -> None:
    """test__get_pdata_path but specifically for windows."""
    assert _get_pdata_path(Path(path), recur, pylint_home) == expected


@pytest.fixture
def linter_stats() -> LinterStats:
    return LinterStats(
        bad_names=BadNames(
            argument=1,
            attr=2,
            klass=3,
            class_attribute=4,
            class_const=5,
            const=6,
            inlinevar=7,
            function=8,
            method=9,
            module=10,
            variable=11,
            typevar=12,
            paramspec=13,
            typevartuple=14,
            typealias=15,
        )
    )


@pytest.mark.parametrize("path", [".tests/", ".tests/a/path/"])
def test_save_and_load_result(path: str, linter_stats: LinterStats) -> None:
    save_results(linter_stats, path)
    loaded = load_results(path)
    assert loaded is not None
    assert loaded.bad_names == linter_stats.bad_names


@pytest.mark.parametrize("path", [".tests", ".tests/a/path/"])
def test_save_and_load_not_a_linter_stats(path: str) -> None:
    # Write a cache that loads but is not a LinterStats (as the old test did with
    # the int 1, now stored as JSON): it must be rejected with a warning.
    data_file = _get_pdata_path(Path(path), 1)
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text(json.dumps(1), encoding="utf-8")
    with pytest.warns(UserWarning) as warn:
        loaded = load_results(path)
        assert loaded is None
    warn_str = str(warn.pop().message)
    assert "old pylint cache with invalid data" in warn_str


def test_load_results_is_none_when_there_is_no_cache(tmp_path: Path) -> None:
    assert load_results("no-such-module", tmp_path) is None


def test_get_pylint_home_falls_back_to_pylint_home() -> None:
    """Without an explicit directory, PYLINTHOME (or its default) is used."""
    assert get_pylint_home() == PYLINT_HOME_PATH
    assert get_pylint_home("") == PYLINT_HOME_PATH


def test_get_pylint_home_prefers_cache_dir(tmp_path: Path) -> None:
    """An explicit directory wins over PYLINTHOME and its default."""
    assert get_pylint_home(tmp_path) == tmp_path
    assert get_pylint_home(str(tmp_path)) == tmp_path


def test_cache_dir_option(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The cache-dir option decides where the statistics are written."""
    source = tmp_path / "mod.py"
    source.write_text('"""A module."""\n', encoding="utf-8")
    cache_dir = tmp_path / "cache"
    monkeypatch.chdir(tmp_path)
    Run([str(source), f"--cache-dir={cache_dir}"], exit=False)
    assert (cache_dir / "mod_1.stats").exists()


def test_cache_dir_from_toml_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """cache-dir can be set from the [tool.pylint.main] table of pyproject.toml."""
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pylint.main]\ncache-dir = "var/cache/pylint"\n', encoding="utf-8"
    )
    source = tmp_path / "mod.py"
    source.write_text('"""A module."""\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    Run([str(source)], exit=False)
    assert (tmp_path / "var" / "cache" / "pylint" / "mod_1.stats").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="No POSIX permissions")
def test_save_results_creates_a_private_directory(
    tmp_path: Path, linter_stats: LinterStats
) -> None:
    pylint_home = tmp_path / "pylint_home"
    save_results(linter_stats, "apple", pylint_home)
    assert pylint_home.stat().st_mode & 0o777 == 0o700


@pytest.mark.skipif(sys.platform == "win32", reason="Symlinks need extra rights")
def test_save_results_does_not_follow_a_planted_symlink(
    tmp_path: Path, linter_stats: LinterStats
) -> None:
    """Another user sharing PYLINT_HOME must not make us overwrite our own files."""
    target = tmp_path / "banana.txt"
    target.write_text("banana", encoding="utf-8")
    data_file = _get_pdata_path(Path("apple"), 1, tmp_path)
    data_file.symlink_to(target)
    save_results(linter_stats, "apple", tmp_path)
    assert target.read_text(encoding="utf-8") == "banana"
    assert not data_file.is_symlink()
    assert load_results("apple", tmp_path) is not None


def test_save_results_does_not_write_through_a_planted_hard_link(
    tmp_path: Path, linter_stats: LinterStats
) -> None:
    target = tmp_path / "banana.txt"
    target.write_text("banana", encoding="utf-8")
    data_file = _get_pdata_path(Path("apple"), 1, tmp_path)
    data_file.hardlink_to(target)
    save_results(linter_stats, "apple", tmp_path)
    assert target.read_text(encoding="utf-8") == "banana"
    assert load_results("apple", tmp_path) is not None


def test_save_results_reports_a_cache_it_cannot_write(
    tmp_path: Path, linter_stats: LinterStats, capsys: pytest.CaptureFixture[str]
) -> None:
    _get_pdata_path(Path("apple"), 1, tmp_path).mkdir()
    save_results(linter_stats, "apple", tmp_path)
    assert "Unable to create file" in capsys.readouterr().err
