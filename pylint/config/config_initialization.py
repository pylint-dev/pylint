# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import sys
import warnings
from collections.abc import Sequence
from glob import glob
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING

from pylint import reporters
from pylint.config import _trust
from pylint.config.config_file_parser import _ConfigurationFileParser
from pylint.config.exceptions import (
    ArgumentPreprocessingError,
    _UnrecognizedOptionError,
)
from pylint.config.find_default_config_files import find_default_py_version
from pylint.utils import utils

if TYPE_CHECKING:
    from pylint.lint import PyLinter


def _py_version_from_requires_python(
    config_file: Path | None, config_file_is_explicit: bool
) -> tuple[int, ...] | None:
    """Return the lower bound of the 'requires-python' that applies, if any.

    A configuration file the user chose is the only one read, even when it is not a
    pyproject.toml and so cannot have a 'requires-python'.
    """
    if config_file is None or not config_file_is_explicit:
        return find_default_py_version()
    if config_file.suffix == ".toml":
        return find_default_py_version(config_file)
    return None


def _config_initialization(  # pylint: disable=too-many-statements,too-many-locals
    linter: PyLinter,
    args_list: list[str],
    reporter: reporters.BaseReporter | reporters.MultiReporter | None = None,
    config_file: str | Path | None = None,
    verbose_mode: bool = False,
    *,
    positional_args: Sequence[str] = (),
    py_version_from_requires_python: bool = True,
    config_file_is_explicit: bool = True,
    trust_config: str | None = None,
) -> None:
    """Parse all available options, read config files and command line arguments and
    set options accordingly.

    Unless ``py_version_from_requires_python`` is False, a 'py-version' the user did
    not set comes from 'requires-python': in ``config_file`` when the user chose it,
    see ``config_file_is_explicit``, otherwise in the pyproject.toml closest to the
    current working directory.
    """
    linter.verbose = verbose_mode
    config_file = Path(config_file) if config_file else None

    # Set the current module to the configuration file
    # to allow raising messages on the configuration file.
    linter.set_current_module(str(config_file) if config_file else "")

    # Read the configuration file
    config_file_parser = _ConfigurationFileParser(verbose_mode, linter)
    try:
        config_data, config_args = config_file_parser.parse_config_file(
            file_path=config_file
        )
    except OSError as ex:
        print(ex, file=sys.stderr)
        sys.exit(32)

    # A configuration file cannot be the one to say whether it is trusted.
    config_data, config_args = _trust.refuse_trust_config_from_a_file(
        config_data, config_args, config_file
    )

    # Decide what to do with the settings that make pylint run code, before any
    # of them is acted on: the exec() and the plugin imports are just below, and
    # the rest is set by argparse from 'config_args' further down.
    if _trust.resolve_mode(trust_config) is _trust.TrustMode.NEVER:
        findings = _trust.find_executable_settings(config_data)
        if findings:
            config_data, config_args = _trust.refuse_executable_settings(
                config_data, config_args, findings, config_file
            )

    # Order --enable=all or --disable=all to come first.
    config_args = _order_all_first(config_args, joined=False)

    # Run init hook, if present, before loading plugins
    if "init-hook" in config_data:
        exec(utils._unquote(config_data["init-hook"]))  # pylint: disable=exec-used

    # Load plugins if specified in the config file
    if "load-plugins" in config_data:
        linter.load_plugin_modules(utils._splitstrip(config_data["load-plugins"]))

    # 'py-version' falls back to the interpreter running pylint, but the project
    # being linted usually supports an older one and says so in its metadata.
    # Set it before parsing, so that the configuration file and the command line
    # still override it, and so that a generated configuration already has it.
    requires_python = (
        _py_version_from_requires_python(config_file, config_file_is_explicit)
        if py_version_from_requires_python
        else None
    )
    if requires_python is not None:
        linter.config.py_version = requires_python

    unrecognized_options_message = None
    # First we parse any options from a configuration file
    try:
        linter._parse_configuration_file(config_args)
    except _UnrecognizedOptionError as exc:
        unrecognized_options_message = ", ".join(exc.options)

    # Run removes --load-plugins / --enable-all-extensions from the arguments after
    # loading them, so record them here or the generated config will leave them out.
    linter.config.load_plugins = tuple(
        dict.fromkeys(
            (
                *linter.config.load_plugins,
                *(
                    modname
                    for modname, module_or_error in linter._dynamic_plugins.items()
                    if not isinstance(module_or_error, ModuleNotFoundError)
                ),
            )
        )
    )

    # Then, if a custom reporter is provided as argument, it may be overridden
    # by file parameters, so we re-set it here. We do this before command line
    # parsing, so it's still overridable by command line options
    if reporter:
        linter.set_reporter(reporter)

    # Set the current module to the command line
    # to allow raising messages on it
    linter.set_current_module("Command line")

    # Now we parse any options from the command line, so they can override
    # the configuration file
    args_list = _order_all_first(args_list, joined=True)
    parsed_args_list = linter._parse_command_line_configuration(args_list)

    # Check if there are any options that we do not recognize
    unrecognized_options: list[str] = []
    for opt in parsed_args_list:
        if opt.startswith("--"):
            unrecognized_options.append(opt[2:])
        elif opt.startswith("-"):
            unrecognized_options.append(opt[1:])
    if unrecognized_options:
        try:
            linter._arg_parser.error(
                f"Unrecognized option found: {', '.join(unrecognized_options)}"
            )
        except SystemExit:
            sys.exit(32)

    # Now that config file and command line options have been loaded
    # with all disables, it is safe to emit messages
    if unrecognized_options_message is not None:
        linter.set_current_module(str(config_file) if config_file else "")
        linter.add_message(
            "unrecognized-option", args=unrecognized_options_message, line=0
        )

    # Parsing an explicit 'py-version' creates a new tuple, even an equal one
    if (
        verbose_mode
        and requires_python is not None
        and linter.config.py_version is requires_python
    ):
        print(
            f"Using py-version {'.'.join(str(part) for part in requires_python)} "
            "from 'requires-python'",
            file=sys.stderr,
        )

    # TODO: Change this to be checked only when upgrading the configuration
    for exc_name in linter.config.overgeneral_exceptions:
        if "." not in exc_name:
            warnings.warn_explicit(
                f"'{exc_name}' is not a proper value for the 'overgeneral-exceptions' option. "
                f"Use fully qualified name (maybe 'builtins.{exc_name}' ?) instead. "
                "This will cease to be checked at runtime when the configuration "
                "upgrader is released.",
                category=UserWarning,
                filename="pylint: Command line or configuration file",
                lineno=1,
                module="pylint",
            )

    linter._emit_stashed_messages()

    # Set the current module to configuration as we don't know where
    # the --load-plugins key is coming from
    linter.set_current_module("Command line or configuration file")

    # We have loaded configuration from config file and command line. Now, we can
    # load plugin specific configuration.
    linter.load_plugin_configuration()

    # Now that plugins are loaded, get list of all fail_on messages, and
    # enable them
    linter.enable_fail_on_messages()

    # Now that fail_on messages are enabled, pass them to colorized reporter
    linter.pass_fail_on_config_to_color_reporter()

    linter._parse_error_mode()

    # Link the base Namespace object on the current directory
    linter._directory_namespaces[Path.cwd()] = (linter.config, {})

    parsed_args_list.extend(positional_args)

    # parsed_args_list should now only be a list of inputs to lint.
    # All other options have been removed from the list. If there are any
    # positional arguments, they override any `files` set in the configuration
    # file.
    if parsed_args_list:
        linter.config.files = list(
            chain.from_iterable(
                # NOTE: 'or [arg]' is needed in the case the input file or directory does
                # not exist and 'glob(arg)' cannot find anything. Without this we would
                # not be able to output the fatal import error for this module later on,
                # as it would get silently ignored.
                glob(arg, recursive=True) or [arg]
                for arg in parsed_args_list
            )
        )


def _order_all_first(config_args: list[str], *, joined: bool) -> list[str]:
    """Reorder config_args such that --enable=all or --disable=all comes first.

    Raise if both are given.

    If joined is True, expect args in the form '--enable=all,for-any-all'.
    If joined is False, expect args in the form '--enable', 'all,for-any-all'.
    """
    indexes_to_prepend = []
    all_action = ""

    for i, arg in enumerate(config_args):
        if joined and arg.startswith(("--enable=", "--disable=")):
            value = arg.split("=")[1]
        elif arg in {"--enable", "--disable"} and i + 1 < len(config_args):
            value = config_args[i + 1]
        else:
            continue

        if "all" not in (msg.strip() for msg in value.split(",")):
            continue

        arg = arg.split("=")[0]
        if all_action and (arg != all_action):
            raise ArgumentPreprocessingError(
                "--enable=all and --disable=all are incompatible."
            )
        all_action = arg

        indexes_to_prepend.append(i)
        if not joined:
            indexes_to_prepend.append(i + 1)

    returned_args = []
    for i in indexes_to_prepend:
        returned_args.append(config_args[i])

    for i, arg in enumerate(config_args):
        if i in indexes_to_prepend:
            continue
        returned_args.append(arg)

    return returned_args
