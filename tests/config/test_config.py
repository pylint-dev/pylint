# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest
from pytest import CaptureFixture

from pylint.config.config_file_parser import _RawConfParser
from pylint.config.exceptions import ArgumentPreprocessingError
from pylint.interfaces import CONFIDENCE_LEVEL_NAMES
from pylint.lint import Run as LintRun
from pylint.reporters import MultiReporter
from pylint.testutils import create_files
from pylint.testutils._run import _Run as Run
from pylint.testutils.configuration_test import run_using_a_configuration_file

HERE = Path(__file__).parent.absolute()
REGRTEST_DATA_DIR = HERE / ".." / "regrtest_data"
EMPTY_MODULE = REGRTEST_DATA_DIR / "empty.py"
FIXME_MODULE = REGRTEST_DATA_DIR / "fixme.py"


def check_configuration_file_reader(
    runner: LintRun,
    expected_disabled: set[str] | None = None,
    expected_jobs: int = 10,
    expected_reports_truthey: bool = True,
) -> None:
    """Check that what we initialized the linter with what was expected."""
    if expected_disabled is None:
        # "logging-not-lazy" and "logging-format-interpolation"
        expected_disabled = {"W1201", "W1202"}
    for msgid in expected_disabled:
        assert not runner.linter.is_message_enabled(msgid)
    assert runner.linter.config.jobs == expected_jobs
    assert bool(runner.linter.config.reports) == expected_reports_truthey


def test_can_read_toml_env_variable(tmp_path: Path, file_to_lint_path: str) -> None:
    """We can read and open a properly formatted toml file."""
    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("""
[tool.pylint."messages control"]
disable = "logging-not-lazy,logging-format-interpolation"
jobs = "10"
reports = "yes"
""")
    env_var = "tmp_path_env"
    os.environ[env_var] = str(config_file)
    runner = run_using_a_configuration_file(f"${env_var}", file_to_lint_path)
    assert runner.linter.msg_status == 0
    check_configuration_file_reader(runner)


def test_unknown_message_id(capsys: CaptureFixture) -> None:
    """Check that we correctly raise a message on an unknown id."""
    Run([str(EMPTY_MODULE), "--disable=12345"], exit=False)
    output = capsys.readouterr()
    assert "Command line:1:0: W0012: Unknown option value for '--disable'" in output.out


def test_unknown_option_name(capsys: CaptureFixture) -> None:
    """Check that we correctly raise a message on an unknown option."""
    with pytest.raises(SystemExit):
        Run([str(EMPTY_MODULE), "--unknown-option=yes"], exit=False)
    output = capsys.readouterr()
    assert "usage: pylint" in output.err
    assert "Unrecognized option" in output.err


def test_unknown_short_option_name(capsys: CaptureFixture) -> None:
    """Check that we correctly raise a message on an unknown short option."""
    with pytest.raises(SystemExit):
        Run([str(EMPTY_MODULE), "-Q"], exit=False)
    output = capsys.readouterr()
    assert "usage: pylint" in output.err
    assert "Unrecognized option" in output.err


def test_unknown_confidence(capsys: CaptureFixture) -> None:
    """Check that we correctly error an unknown confidence value."""
    with pytest.raises(SystemExit):
        Run([str(EMPTY_MODULE), "--confidence=UNKNOWN_CONFIG"], exit=False)
    output = capsys.readouterr()
    assert "argument --confidence: UNKNOWN_CONFIG should be in" in output.err


@pytest.mark.parametrize(
    "output_format",
    ["colorized,no-header", "text,json2", "json2:{tmp}/out.json,text,github"],
)
def test_several_output_formats_writing_to_stdout(
    capsys: CaptureFixture, tmp_path: Path, output_format: str
) -> None:
    """Check that we error when more than one output format writes to stdout."""
    with pytest.raises(SystemExit):
        Run(
            [
                str(EMPTY_MODULE),
                f"--output-format={output_format.format(tmp=tmp_path)}",
            ],
            exit=False,
        )
    output = capsys.readouterr()
    assert "usage: pylint" in output.err
    assert "only one output format can write to stdout" in output.err


def test_unknown_reporter(capsys: CaptureFixture) -> None:
    """Check that an unknown reporter is a usage error, not a traceback."""
    with pytest.raises(SystemExit):
        Run([str(EMPTY_MODULE), "--output-format=does-not-exist"], exit=False)
    output = capsys.readouterr()
    assert "usage: pylint" in output.err
    assert "unknown reporter 'does-not-exist'" in output.err


def test_unwritable_reporter_output_is_usage_error(
    capsys: CaptureFixture[str], tmp_path: Path
) -> None:
    """Check that an invalid reporter output path is a usage error."""
    output_file = tmp_path / "missing" / "out.json"
    with pytest.raises(SystemExit):
        Run(
            [
                str(EMPTY_MODULE),
                f"--output-format=json2:{output_file},text",
            ],
            exit=False,
        )
    output = capsys.readouterr()
    assert "usage: pylint" in output.err
    assert "cannot write to reporter output file" in output.err


def test_one_output_format_writing_to_stdout(tmp_path: Path) -> None:
    """Formats sent to a file can be combined with one format on stdout."""
    json_file = tmp_path / "out.json"
    runner = Run(
        [str(EMPTY_MODULE), f"--output-format=json2:{json_file},colorized"],
        exit=False,
    )
    # Ensure the output file is flushed and closed
    reporter = runner.linter.reporter
    assert isinstance(reporter, MultiReporter)
    reporter.close_output_files()
    assert json_file.exists()


def test_empty_confidence() -> None:
    """An empty confidence value indicates all errors should be emitted."""
    r = Run([str(EMPTY_MODULE), "--confidence="], exit=False)
    assert r.linter.config.confidence == CONFIDENCE_LEVEL_NAMES


def test_unknown_yes_no(capsys: CaptureFixture) -> None:
    """Check that we correctly error on an unknown yes/no value."""
    with pytest.raises(SystemExit):
        Run([str(EMPTY_MODULE), "--reports=maybe"], exit=False)
    output = capsys.readouterr()
    assert "Invalid yn value 'maybe', should be in " in output.err


def test_unknown_py_version(capsys: CaptureFixture) -> None:
    """Check that we correctly error on an unknown python-version."""
    with pytest.raises(SystemExit):
        Run([str(EMPTY_MODULE), "--py-version=the-newest"], exit=False)
    output = capsys.readouterr()
    assert "the-newest has an invalid format, should be a version string." in output.err


def _write_project(directory: Path, requires_python: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    pyproject = directory / "pyproject.toml"
    pyproject.write_text(
        f'[project]\nrequires-python = "{requires_python}"\n', encoding="utf-8"
    )
    return pyproject


def test_py_version_from_requires_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check that 'py-version' defaults to the project's oldest supported version."""
    _write_project(tmp_path, ">=3.8")
    # A configuration file pylint finds by itself does not stop the search
    (tmp_path / ".pylintrc").write_text("[MAIN]\n", encoding="utf-8")
    module = tmp_path / "empty.py"
    module.write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    run = LintRun([str(module)], exit=False)
    assert run.linter.config.py_version == (3, 8)

    # An explicit value always wins over the project metadata
    run = LintRun([str(module), "--py-version=3.12"], exit=False)
    assert run.linter.config.py_version == (3, 12)


def test_py_version_from_configuration_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check that 'py-version' set next to 'requires-python' is the one used."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\nrequires-python = ">=3.8"\n\n'
        '[tool.pylint.main]\npy-version = "3.11"\n',
        encoding="utf-8",
    )
    module = tmp_path / "empty.py"
    module.write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    run = Run([str(module), f"--rcfile={pyproject}"], exit=False)
    assert run.linter.config.py_version == (3, 11)


def test_py_version_from_explicit_configuration_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: CaptureFixture
) -> None:
    """Check that only the configuration file given with --rcfile is read."""
    _write_project(tmp_path, ">=3.8")
    apple = _write_project(tmp_path / "apple", ">=3.9")
    module = tmp_path / "apple" / "empty.py"
    module.write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    run = Run([str(module), f"--rcfile={apple}", "--verbose"], exit=False)
    assert run.linter.config.py_version == (3, 9)
    assert "Using py-version 3.9 from 'requires-python'" in capsys.readouterr().err

    # The testing pylintrc given with --rcfile cannot have a 'requires-python'
    run = Run([str(module)], exit=False)
    assert run.linter.config.py_version == sys.version_info[:2]


def test_generated_configuration_has_requires_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: CaptureFixture
) -> None:
    """Check that a generated configuration does not pin the running interpreter.

    Once written in the configuration file, the value is explicit and would
    override 'requires-python' from then on.
    """
    pyproject = _write_project(tmp_path, ">=3.8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        Run([f"--rcfile={pyproject}", "--generate-toml-config"])
    assert 'py-version = "3.8"' in capsys.readouterr().out


def test_py_version_without_requires_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check that we fall back to the running interpreter."""
    (tmp_path / ".pylintrc").write_text("[MAIN]\n", encoding="utf-8")
    module = tmp_path / "empty.py"
    module.write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    run = LintRun([str(module)], exit=False)
    assert run.linter.config.py_version == sys.version_info[:2]


CSV_REGEX_COMMA_CASES = [
    ("foo", ["foo"]),
    ("foo,bar", ["foo", "bar"]),
    ("foo, bar", ["foo", "bar"]),
    ("foo, bar{1,3}", ["foo", "bar{1,3}"]),
]


@pytest.mark.parametrize("in_string,expected", CSV_REGEX_COMMA_CASES)
def test_csv_regex_comma_in_quantifier(in_string: str, expected: list[str]) -> None:
    """Check that we correctly parse a comma-separated regex when there are one
    or more commas within quantifier expressions.
    """

    def _template_run(in_string: str) -> list[re.Pattern[Any]]:
        r = Run(
            [str(EMPTY_MODULE), rf"--bad-names-rgx={in_string}"],
            exit=False,
        )
        bad_names_rgxs: list[re.Pattern[Any]] = r.linter.config.bad_names_rgxs
        return bad_names_rgxs

    assert _template_run(in_string) == [re.compile(regex) for regex in expected]


def test_regex_error(capsys: CaptureFixture) -> None:
    """Check that we correctly error when an option is passed whose value is an invalid regular expression."""
    with pytest.raises(SystemExit):
        Run(
            [str(EMPTY_MODULE), r"--function-rgx=[\p{Han}a-z_][\p{Han}a-z0-9_]{2,30}$"],
            exit=False,
        )
    output = capsys.readouterr()

    assertString = (
        r"Error in provided regular expression: [\p{Han}a-z_][\p{Han}a-z0-9_]{2,30}$ "
        r"beginning at index 1: bad escape \p"
    )
    assert assertString in output.err


def test_csv_regex_error(capsys: CaptureFixture) -> None:
    """Check that we correctly error when an option is passed and one
    of its comma-separated regular expressions values is an invalid regular expression.
    """
    with pytest.raises(SystemExit):
        Run(
            [str(EMPTY_MODULE), r"--bad-names-rgx=(foo{1,}, foo{1,3}})"],
            exit=False,
        )
    output = capsys.readouterr()
    assert (
        r"Error in provided regular expression: (foo{1,} beginning at index 0: missing ), unterminated subpattern"
        in output.err
    )


def test_short_verbose(capsys: CaptureFixture) -> None:
    """Check that we correctly handle the -v flag."""
    Run([str(EMPTY_MODULE), "-v"], exit=False)
    output = capsys.readouterr()
    assert "Using config file" in output.err


def test_argument_separator() -> None:
    """Check that we support using '--' to separate argument types.

    Reported in https://github.com/pylint-dev/pylint/issues/7003.
    """
    runner = Run(["--", str(EMPTY_MODULE)], exit=False)
    assert not runner.linter.stats.by_msg


def test_clear_cache_post_run() -> None:
    modname = "changing.py"
    with TemporaryDirectory() as tmp_dir:
        create_files([modname], tmp_dir)
        module = tmp_dir + os.sep + modname
        # Run class does not produce the wanted failure
        # must use LintRun to get pylint.lint.Run
        run_before_edit = LintRun([module, "--clear-cache-post-run=y"], exit=False)
        with open(module, mode="a", encoding="utf-8") as f:
            f.write("undefined\n")
        run_after_edit = LintRun([module, "--clear-cache-post-run=y"], exit=False)

    assert not run_before_edit.linter.stats.by_msg
    assert run_after_edit.linter.stats.by_msg


def test_enable_all_disable_all_mutually_exclusive() -> None:
    with pytest.raises(ArgumentPreprocessingError):
        runner = Run(["--enable=all", "--disable=all", str(EMPTY_MODULE)], exit=False)

    runner = Run(["--enable=all", "--enable=all", str(EMPTY_MODULE)], exit=False)
    assert not runner.linter.stats.by_msg

    with pytest.raises(ArgumentPreprocessingError):
        run_using_a_configuration_file(
            HERE
            / "functional"
            / "toml"
            / "toml_with_mutually_exclusive_disable_enable_all.toml",
        )


def test_disable_before_enable_all_takes_effect() -> None:
    runner = Run(["--disable=fixme", "--enable=all", str(FIXME_MODULE)], exit=False)
    assert not runner.linter.stats.by_msg

    toml_runner = run_using_a_configuration_file(
        HERE
        / "functional"
        / "toml"
        / "toml_with_specific_disable_before_enable_all.toml",
    )
    assert not toml_runner.linter.is_message_enabled("fixme")


def test_enable_before_disable_all_takes_effect() -> None:
    runner = Run(["--enable=fixme", "--disable=all", str(FIXME_MODULE)], exit=False)
    assert runner.linter.stats.by_msg

    toml_runner = run_using_a_configuration_file(
        HERE
        / "functional"
        / "toml"
        / "toml_with_specific_enable_before_disable_all.toml",
    )
    assert toml_runner.linter.is_message_enabled("fixme")


def test_files_option_parsed_from_toml() -> None:
    """The ``files`` option is read from a TOML configuration file."""
    runner = run_using_a_configuration_file(
        HERE / "functional" / "toml" / "toml_with_files.toml",
        file_to_lint=None,
    )
    assert runner.linter.config.files == ["src", "tests/regression"]


def test_files_option_parsed_from_ini() -> None:
    """The ``files`` option is read from an INI configuration file."""
    runner = run_using_a_configuration_file(
        HERE / "functional" / "ini" / "pylintrc_with_files.ini",
        file_to_lint=None,
    )
    assert runner.linter.config.files == ["src", "tests/regression"]


def test_files_option_overridden_by_positional_args() -> None:
    """Positional CLI arguments override ``files`` set in a config file."""
    runner = run_using_a_configuration_file(
        HERE / "functional" / "toml" / "toml_with_files.toml",
        file_to_lint=str(EMPTY_MODULE),
    )
    assert runner.linter.config.files == [str(EMPTY_MODULE)]


def test_files_option_overridden_by_files_flag() -> None:
    """The ``--files`` CLI flag overrides ``files`` set in a config file."""
    config_path = HERE / "functional" / "toml" / "toml_with_files.toml"
    runner = Run(
        ["--rcfile", str(config_path), "--files", str(EMPTY_MODULE)], exit=False
    )
    assert runner.linter.config.files == [str(EMPTY_MODULE)]


def test_toml_boolean_options_false(tmp_path: Path) -> None:
    """Boolean options with false values in TOML files disable the flags."""
    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("""
[tool.pylint.main]
exit-zero = false
from-stdin = false
""")
    runner = run_using_a_configuration_file(config_file, str(EMPTY_MODULE))
    assert runner.linter.config.exit_zero is False
    assert runner.linter.config.from_stdin is False


def test_toml_boolean_options_true(tmp_path: Path) -> None:
    """Boolean options with true values in TOML files enable the flags."""
    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("""
[tool.pylint.main]
exit-zero = true
""")
    runner = run_using_a_configuration_file(config_file, str(EMPTY_MODULE))
    assert runner.linter.config.exit_zero is True


def test_ini_boolean_options(tmp_path: Path) -> None:
    """Boolean options in INI files respect false and true values."""
    config_file = tmp_path / "pylintrc"
    config_file.write_text("""
[MAIN]
exit-zero = false
from-stdin = no
""")
    runner = run_using_a_configuration_file(config_file, str(EMPTY_MODULE))
    assert runner.linter.config.exit_zero is False
    assert runner.linter.config.from_stdin is False


def test_boolean_options_cli_override(tmp_path: Path) -> None:
    """CLI flags override boolean options set in configuration files."""
    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("""
[tool.pylint.main]
exit-zero = false
""")
    runner = Run(
        ["--rcfile", str(config_file), "--exit-zero", str(EMPTY_MODULE)],
        exit=False,
    )
    assert runner.linter.config.exit_zero is True


def test_parse_toml_file_store_true_options(tmp_path: Path) -> None:
    """The TOML parser leaves out the flag for a false store_true value."""
    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("""
[tool.pylint.main]
exit-zero = false
from-stdin = true
jobs = 10
""")
    _, options = _RawConfParser.parse_toml_file(
        config_file, {"exit-zero", "from-stdin"}
    )
    assert options == ["--from-stdin", "--jobs", "10"]

    # Without the set of store_true options the previous behaviour is kept.
    _, options = _RawConfParser.parse_toml_file(config_file)
    assert options == [
        "--exit-zero",
        "False",
        "--from-stdin",
        "True",
        "--jobs",
        "10",
    ]


def test_parse_toml_file_top_level_store_true_option(tmp_path: Path) -> None:
    """A store_true option directly under [tool.pylint] is handled too."""
    config_file = tmp_path / "pyproject.toml"
    config_file.write_text("[tool.pylint]\nexit-zero = false\n")
    _, options = _RawConfParser.parse_toml_file(config_file, {"exit-zero"})
    assert options == []


def test_parse_ini_file_store_true_options(tmp_path: Path) -> None:
    """The INI parser leaves out the flag for a false store_true value."""
    config_file = tmp_path / "pylintrc"
    config_file.write_text("""
[MAIN]
exit-zero = no
from-stdin = yes
jobs = 10
""")
    _, options = _RawConfParser.parse_ini_file(config_file, {"exit-zero", "from-stdin"})
    assert options == ["--from-stdin", "--jobs", "10"]


def test_parse_ini_file_unrecognized_boolean_value(tmp_path: Path) -> None:
    """A value that is not a boolean keeps the previous behaviour."""
    config_file = tmp_path / "pylintrc"
    config_file.write_text("""
[MAIN]
exit-zero = maybe
""")
    _, options = _RawConfParser.parse_ini_file(config_file, {"exit-zero"})
    assert options == ["--exit-zero", "maybe"]


@pytest.mark.parametrize("value, expected", [("false", False), ("true", True)])
@pytest.mark.parametrize(
    "name, section",
    [("pyproject.toml", "tool.pylint.main"), ("pylintrc", "MAIN")],
)
def test_errors_only_boolean(
    tmp_path: Path, name: str, section: str, value: str, expected: bool
) -> None:
    """A false value for errors-only leaves errors-only mode off."""
    config_file = tmp_path / name
    config_file.write_text(f"[{section}]\nerrors-only = {value}\n")
    runner = run_using_a_configuration_file(config_file, str(EMPTY_MODULE))
    assert runner.linter._error_mode is expected
