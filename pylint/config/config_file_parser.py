# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Configuration file parser class."""

from __future__ import annotations

import argparse
import configparser
import os
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pylint.config.argument import _yn_transformer
from pylint.config.callback_actions import _ErrorsOnlyModeAction
from pylint.config.utils import _parse_rich_type_value

if TYPE_CHECKING:
    from pylint.lint import PyLinter

PylintConfigFileData = tuple[dict[str, str], list[str]]


class _RawConfParser:
    """Class to parse various formats of configuration files."""

    @staticmethod
    def _store_true_arguments(
        config: str, value: Any, store_true_options: set[str] | None
    ) -> list[str] | None:
        """Return the command line arguments for a boolean config value.

        ``store_true`` options take no value on the command line, so a
        false value means the flag is left out entirely while a true
        value means the flag is passed on its own. Return None when the
        option is not a ``store_true`` option or the value cannot be
        read as a boolean, so the caller keeps the default handling.
        """
        if not store_true_options or config not in store_true_options:
            return None
        if isinstance(value, bool):
            enabled = value
        else:
            try:
                enabled = _yn_transformer(str(value))
            except argparse.ArgumentTypeError:
                return None
        if enabled:
            return [f"--{config}"]
        return []

    @staticmethod
    def parse_ini_file(
        file_path: Path, store_true_options: set[str] | None = None
    ) -> PylintConfigFileData:
        """Parse and handle errors of an ini configuration file.

        Raises ``configparser.Error``.
        """
        parser = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
        # Use this encoding in order to strip the BOM marker, if any.
        with open(file_path, encoding="utf_8_sig") as fp:
            parser.read_file(fp)

        config_content: dict[str, str] = {}
        options: list[str] = []
        ini_file_with_sections = _RawConfParser._ini_file_with_sections(file_path)
        for section in parser.sections():
            if ini_file_with_sections and not section.startswith("pylint"):
                continue
            for option, value in parser[section].items():
                config_content[option] = value
                arguments = _RawConfParser._store_true_arguments(
                    option, value, store_true_options
                )
                if arguments is None:
                    options += [f"--{option}", value]
                else:
                    options += arguments
        return config_content, options

    @staticmethod
    def _ini_file_with_sections(file_path: Path) -> bool:
        """Return whether the file uses sections."""
        if "setup.cfg" in file_path.parts:
            return True
        if "tox.ini" in file_path.parts:
            return True
        return False

    @staticmethod
    def parse_toml_file(
        file_path: Path, store_true_options: set[str] | None = None
    ) -> PylintConfigFileData:
        """Parse and handle errors of a toml configuration file.

        Raises ``tomllib.TOMLDecodeError``.
        """
        with open(file_path, mode="rb") as fp:
            content = tomllib.load(fp)
        try:
            sections_values = content["tool"]["pylint"]
        except KeyError:
            return {}, []

        config_content: dict[str, str] = {}
        options: list[str] = []
        for opt, values in sections_values.items():
            if isinstance(values, dict):
                for config, value in values.items():
                    arguments = _RawConfParser._store_true_arguments(
                        config, value, store_true_options
                    )
                    if arguments is None:
                        value = _parse_rich_type_value(value)
                        config_content[config] = value
                        options += [f"--{config}", value]
                    else:
                        config_content[config] = str(value)
                        options += arguments
            else:
                arguments = _RawConfParser._store_true_arguments(
                    opt, values, store_true_options
                )
                if arguments is None:
                    values = _parse_rich_type_value(values)
                    config_content[opt] = values
                    options += [f"--{opt}", values]
                else:
                    config_content[opt] = str(values)
                    options += arguments
        return config_content, options

    @staticmethod
    def parse_config_file(
        file_path: Path | None,
        verbose: bool,
        store_true_options: set[str] | None = None,
    ) -> PylintConfigFileData:
        """Parse a config file and return str-str pairs.

        Raises ``tomllib.TOMLDecodeError``, ``configparser.Error``.
        """
        if file_path is None:
            if verbose:
                print(
                    "No config file found, using default configuration", file=sys.stderr
                )
            return {}, []

        file_path = Path(os.path.expandvars(file_path)).expanduser()
        if not file_path.exists():
            raise OSError(f"The config file {file_path} doesn't exist!")

        if verbose:
            print(f"Using config file {file_path}", file=sys.stderr)

        if file_path.suffix == ".toml":
            return _RawConfParser.parse_toml_file(file_path, store_true_options)
        return _RawConfParser.parse_ini_file(file_path, store_true_options)


class _ConfigurationFileParser:
    """Class to parse various formats of configuration files."""

    def __init__(self, verbose: bool, linter: PyLinter) -> None:
        self.verbose_mode = verbose
        self.linter = linter

    def parse_config_file(self, file_path: Path | None) -> PylintConfigFileData:
        """Parse a config file and return str-str pairs."""
        # Collect the store_true options so the config file parser can
        # handle boolean values for them. A store_true option takes no
        # value on the command line, so a false value in a config file
        # must leave the flag out instead of passing the value along.
        store_true_options = {
            opt_string.lstrip("-")
            for action in self.linter._arg_parser._actions
            if isinstance(action, (argparse._StoreTrueAction, _ErrorsOnlyModeAction))
            for opt_string in action.option_strings
        }
        try:
            return _RawConfParser.parse_config_file(
                file_path, self.verbose_mode, store_true_options
            )
        except (configparser.Error, tomllib.TOMLDecodeError) as e:
            self.linter.add_message("config-parse-error", line=0, args=str(e))
            return {}, []
