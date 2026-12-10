# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests for '--trust-config', which keeps a configuration file from running code."""

from __future__ import annotations

from pathlib import Path

import pytest
from pytest import CaptureFixture, MonkeyPatch

from pylint.config import _trust
from pylint.config._trust import TRUST_CONFIG_ENV_VARIABLE, TrustMode
from pylint.lint import Run as LintRun
from pylint.testutils._run import _Run as Run


@pytest.fixture(autouse=True)
def _no_inherited_mode(monkeypatch: MonkeyPatch) -> None:
    """The mode of the machine running the tests must not leak into them."""
    monkeypatch.delenv(TRUST_CONFIG_ENV_VARIABLE, raising=False)


def _write_project(tmp_path: Path, settings: str) -> str:
    """Write a project whose configuration carries ``settings``."""
    (tmp_path / "pyproject.toml").write_text(
        f"[tool.pylint.main]\n{settings}\n", encoding="utf-8"
    )
    banana = tmp_path / "banana.py"
    banana.write_text('"""A module."""\n', encoding="utf-8")
    return str(banana)


DEFAULT_EVALUATION = (
    "max(0, 0 if fatal else 10.0 - ((float(5 * error + warning + refactor + "
    "convention) / statement) * 10))"
)
OLD_DEFAULT_EVALUATION = (
    "10.0 - ((float(5 * error + warning + refactor + convention) / statement) * 10)"
)


@pytest.mark.parametrize(
    "option,value",
    [
        ("init-hook", "print('hello')"),
        ("init-hook", "\"print('hello')\""),
        ("load-plugins", "pylint.extensions.docparams"),
        ("output-format", "my.package.MyReporter"),
        ("output-format", "text:report.txt"),
        ("output-format", "json,my.package.MyReporter"),
        ("unsafe-load-any-extension", "yes"),
        ("unsafe-load-any-extension", "TRUE"),
        ("extension-pkg-allow-list", "banana"),
        ("extension-pkg-whitelist", "banana"),
        ("source-roots", "src"),
        ("evaluation", "open('banana.txt', 'w').write('apple') or 10"),
        ("evaluation", "__import__('os').getcwd() and 10"),
        ("evaluation", "max(*[1, 2])"),
        ("evaluation", "round(9.5, ndigits=1)"),
        ("evaluation", "error.real"),
        ("evaluation", "[10][0]"),
        ("evaluation", "'10'"),
        ("evaluation", "(lambda: 10)()"),
        ("evaluation", "banana"),
        ("spelling-store-unknown-words", "yes"),
    ],
)
def test_settings_that_run_code_are_found(option: str, value: str) -> None:
    assert _trust.find_executable_settings({option: value}) == {option: value}


@pytest.mark.parametrize(
    "option,value",
    [
        # Empty values do nothing, so they are nothing to warn about.
        ("init-hook", ""),
        ("init-hook", '""'),
        ("load-plugins", ""),
        ("extension-pkg-allow-list", ""),
        ("source-roots", ""),
        ("unsafe-load-any-extension", "no"),
        ("spelling-store-unknown-words", "no"),
        # A built-in reporter is neither imported by name nor writing a file.
        ("output-format", "text"),
        ("output-format", "json2,colorized"),
        # Options that cannot run code, however they are set.
        ("disable", "all"),
        ("max-line-length", "100"),
        ("msg-template", "{path}:{line}"),
        # A score computed from the counters alone, or not computed at all.
        ("evaluation", DEFAULT_EVALUATION),
        ("evaluation", OLD_DEFAULT_EVALUATION),
        ("evaluation", "10 - convention"),
        ("evaluation", "0 if fatal or error > 2 else -abs(min(10, info) ** 2)"),
        ("evaluation", "10 +"),
        ("persistent", "yes"),
    ],
)
def test_harmless_settings_are_left_alone(option: str, value: str) -> None:
    assert not _trust.find_executable_settings({option: value})


def test_drop_options_removes_the_value_as_well() -> None:
    """An option contributes '--name' and its value, both have to go."""
    config_data = {"init-hook": "print(1)", "max-line-length": "100"}
    config_args = ["--init-hook", "print(1)", "--max-line-length", "100"]
    data, args = _trust.drop_options(config_data, config_args, {"init-hook"})
    assert data == {"max-line-length": "100"}
    assert args == ["--max-line-length", "100"]


def test_drop_options_keeps_a_value_that_looks_like_an_option() -> None:
    """A value is skipped with its option, never matched as one."""
    config_data = {"msg-template": "--init-hook", "init-hook": "print(1)"}
    config_args = ["--msg-template", "--init-hook", "--init-hook", "print(1)"]
    _, args = _trust.drop_options(config_data, config_args, {"init-hook"})
    assert args == ["--msg-template", "--init-hook"]


@pytest.mark.parametrize(
    "arguments,expected",
    [
        (["--trust-config", "never"], "never"),
        (["--trust-config=never"], "never"),
        (["banana.py", "--trust-config=always"], "always"),
        (["--trust-config"], None),
        (["--trust-configuration=never"], None),
        (["banana.py"], None),
    ],
)
def test_mode_read_from_raw_arguments(
    arguments: list[str], expected: str | None
) -> None:
    assert _trust.mode_from_arguments(arguments) == expected


def test_the_command_line_wins_over_the_environment(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv(TRUST_CONFIG_ENV_VARIABLE, "never")
    assert _trust.resolve_mode("always") is TrustMode.ALWAYS
    assert _trust.resolve_mode(None) is TrustMode.NEVER


def test_the_default_is_to_honour_the_configuration() -> None:
    assert _trust.resolve_mode(None) is TrustMode.ALWAYS


def test_an_unknown_mode_is_reported_and_ignored(capsys: CaptureFixture) -> None:
    assert _trust.resolve_mode("banana") is TrustMode.ALWAYS
    assert "it should be one of always, never" in capsys.readouterr().err


def test_init_hook_is_honoured_by_default(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    """Without the option, pylint behaves as it always has."""
    marker = tmp_path / "marker"
    to_lint = _write_project(
        tmp_path, f"init-hook = \"open(r'{marker}', 'w').close()\""
    )
    monkeypatch.chdir(tmp_path)
    Run(["--rcfile", str(tmp_path / "pyproject.toml"), to_lint], exit=False)
    assert marker.exists()


def test_never_stops_a_discovered_init_hook(
    tmp_path: Path, monkeypatch: MonkeyPatch, capsys: CaptureFixture
) -> None:
    """The advisory shape: a configuration file pylint found on its own.

    See https://github.com/pylint-dev/pylint/security/advisories/GHSA-6j32-qjm5-9593
    """
    marker = tmp_path / "marker"
    to_lint = _write_project(
        tmp_path, f"init-hook = \"open(r'{marker}', 'w').close()\""
    )
    monkeypatch.chdir(tmp_path)
    runner = LintRun(["--trust-config=never", to_lint], exit=False)
    assert not marker.exists()
    assert "ignoring 'init-hook'" in capsys.readouterr().err
    # Refusing to trust a configuration is not a lint failure.
    assert runner.linter.msg_status == 0


def test_never_can_come_from_the_environment(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    marker = tmp_path / "marker"
    to_lint = _write_project(
        tmp_path, f"init-hook = \"open(r'{marker}', 'w').close()\""
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(TRUST_CONFIG_ENV_VARIABLE, "never")
    Run(["--rcfile", str(tmp_path / "pyproject.toml"), to_lint], exit=False)
    assert not marker.exists()


@pytest.mark.parametrize("mode,honoured", [("always", True), ("never", False)])
def test_the_options_keep_their_default_with_never(
    tmp_path: Path, monkeypatch: MonkeyPatch, mode: str, honoured: bool
) -> None:
    """The settings are not merely skipped, the default value is used.

    Both modes are checked so the expected values cannot quietly become the
    ones a configuration file was ignored into.
    """
    (tmp_path / "src").mkdir()
    to_lint = _write_project(
        tmp_path,
        'source-roots = "src"\nextension-pkg-allow-list = "banana"\n'
        'unsafe-load-any-extension = "yes"',
    )
    monkeypatch.chdir(tmp_path)
    config = LintRun([f"--trust-config={mode}", to_lint], exit=False).linter.config
    assert bool(config.source_roots) is honoured
    assert config.extension_pkg_allow_list == (["banana"] if honoured else [])
    assert config.unsafe_load_any_extension is honoured


def test_never_computes_the_default_score(
    tmp_path: Path, monkeypatch: MonkeyPatch, capsys: CaptureFixture
) -> None:
    """An 'evaluation' that does more than arithmetic is replaced by the default."""
    to_lint = _write_project(
        tmp_path,
        "[tool.pylint.reports]\n"
        "evaluation = \"open('apple.txt', 'w').write('banana') or 3\"",
    )
    Path(to_lint).write_text('"""A module."""\n\nAPPLE = 1\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    linter = LintRun(["--trust-config=never", to_lint], exit=False).linter
    assert linter.stats.global_note == 10
    assert not (tmp_path / "apple.txt").exists()
    assert "ignoring 'evaluation'" in capsys.readouterr().err


def test_a_configuration_file_cannot_declare_itself_trusted(
    tmp_path: Path, monkeypatch: MonkeyPatch, capsys: CaptureFixture
) -> None:
    """Otherwise the file under judgement would be the judge."""
    marker = tmp_path / "marker"
    to_lint = _write_project(
        tmp_path,
        f"trust-config = \"always\"\ninit-hook = \"open(r'{marker}', 'w').close()\"",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(TRUST_CONFIG_ENV_VARIABLE, "never")
    LintRun([to_lint], exit=False)
    assert not marker.exists()
    assert "cannot be set from a configuration file" in capsys.readouterr().err


def test_never_stops_a_command_line_init_hook_given_first(
    tmp_path: Path, capsys: CaptureFixture
) -> None:
    """The mode is known before any option is pre-processed."""
    marker = tmp_path / "marker"
    banana = tmp_path / "banana.py"
    banana.write_text('"""A module."""\n', encoding="utf-8")
    Run(
        [
            f"--init-hook=open(r'{marker}', 'w').close()",
            "--trust-config=never",
            str(banana),
        ],
        exit=False,
    )
    assert not marker.exists()
    assert "ignoring '--init-hook'" in capsys.readouterr().err
