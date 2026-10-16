# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import os
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar

from pylint import config
from pylint.checkers.clear_lru_cache import clear_lru_caches
from pylint.config._pylint_config import (
    _handle_pylint_config_commands,
    _register_generate_config_options,
)
from pylint.config.config_initialization import _config_initialization
from pylint.config.exceptions import ArgumentPreprocessingError
from pylint.config.utils import _preprocess_options
from pylint.constants import full_version
from pylint.lint.base_options import _make_run_options
from pylint.lint.fixer import MAX_FIX_PASSES, FixSummary, fix_files, unified_diff
from pylint.lint.pylinter import (
    MANAGER,
    PyLinter,
    _handle_force_color_no_color,
    _read_color_env,
)
from pylint.message import Applicability
from pylint.reporters import MultiReporter
from pylint.reporters.base_reporter import BaseReporter


def _query_cpu() -> int | None:
    """Try to determine number of CPUs allotted in a docker container.

    This is based on discussion and copied from suggestions in
    https://bugs.python.org/issue36054.
    """
    if Path("/sys/fs/cgroup/cpu.max").is_file():
        avail_cpu = _query_cpu_cgroupv2()
    else:
        avail_cpu = _query_cpu_cgroupsv1()
    return _query_cpu_handle_k8s_pods(avail_cpu)


def _query_cpu_cgroupv2() -> int | None:
    avail_cpu = None
    with open("/sys/fs/cgroup/cpu.max", encoding="utf-8") as file:
        line = file.read().rstrip()
        fields = line.split()
        if len(fields) == 2:
            str_cpu_quota = fields[0]
            cpu_period = int(fields[1])
            # Make sure this is not in an unconstrained cgroup
            if str_cpu_quota != "max":
                cpu_quota = int(str_cpu_quota)
                avail_cpu = int(cpu_quota / cpu_period)
    return avail_cpu


def _query_cpu_cgroupsv1() -> int | None:
    cpu_quota, avail_cpu = None, None
    if Path("/sys/fs/cgroup/cpu/cpu.cfs_quota_us").is_file():
        with open("/sys/fs/cgroup/cpu/cpu.cfs_quota_us", encoding="utf-8") as file:
            # Not useful for AWS Batch based jobs as result is -1, but works on local linux systems
            cpu_quota = int(file.read().rstrip())

    if (
        cpu_quota
        and cpu_quota != -1
        and Path("/sys/fs/cgroup/cpu/cpu.cfs_period_us").is_file()
    ):
        with open("/sys/fs/cgroup/cpu/cpu.cfs_period_us", encoding="utf-8") as file:
            cpu_period = int(file.read().rstrip())
        # Divide quota by period and you should get num of allotted CPU to the container,
        # rounded down if fractional.
        avail_cpu = int(cpu_quota / cpu_period)
    elif Path("/sys/fs/cgroup/cpu/cpu.shares").is_file():
        with open("/sys/fs/cgroup/cpu/cpu.shares", encoding="utf-8") as file:
            cpu_shares = int(file.read().rstrip())
        # For AWS, gives correct value * 1024.
        if cpu_shares != 1024:  # the default
            avail_cpu = int(cpu_shares / 1024)
    return avail_cpu


def _query_cpu_handle_k8s_pods(avail_cpu: int | None) -> int | None:
    # In K8s Pods also a fraction of a single core could be available
    # As multiprocessing is not able to run only a "fraction" of process
    # assume we have 1 CPU available
    if avail_cpu == 0:
        avail_cpu = 1

    return avail_cpu


def _cpu_count() -> int:
    """Use sched_affinity if available for virtualized or containerized
    environments.
    """
    cpu_share = _query_cpu()
    cpu_count = None
    sched_getaffinity = getattr(os, "sched_getaffinity", None)
    # pylint: disable=not-callable,using-constant-test,useless-suppression
    if sched_getaffinity:
        cpu_count = len(sched_getaffinity(0))
    else:
        try:
            import multiprocessing  # pylint: disable=import-outside-toplevel

            cpu_count = multiprocessing.cpu_count()
        except ImportError:
            cpu_count = 1
    if sys.platform == "win32":
        # See also https://github.com/python/cpython/issues/94242
        cpu_count = min(cpu_count, 56)  # pragma: no cover
    if cpu_share is not None:
        return min(cpu_share, cpu_count)
    return cpu_count


def _allowed_applicabilities(unsafe_fixes: bool) -> set[Applicability]:
    if unsafe_fixes:
        return {Applicability.SAFE, Applicability.UNSAFE}
    return {Applicability.SAFE}


def _report_fix_summary(summary: FixSummary, *, written: bool) -> None:
    if summary.applied:
        print(
            f"{'Fixed' if written else 'Would fix'} {summary.applied} message(s) "
            f"in {len(summary.fixed_sources)} file(s).",
            file=sys.stderr,
        )
    for path, error in summary.broken.items():
        print(
            f"The fixes of {path} produced invalid code ({error.msg}, line "
            f"{error.lineno}), the file was left unchanged. Please report this "
            "bug to https://github.com/pylint-dev/pylint/issues.",
            file=sys.stderr,
        )
    if summary.not_converged:
        print(
            f"The fixes did not converge after {MAX_FIX_PASSES} passes for: "
            f"{', '.join(summary.not_converged)}. Please report this bug to "
            "https://github.com/pylint-dev/pylint/issues.",
            file=sys.stderr,
        )


def _fix_files_and_report(linter: PyLinter) -> FixSummary:
    """Fix the files, or print the diff of the fixes with ``--fix-diff``."""
    if linter.config.from_stdin:
        print(
            "--fix and --fix-diff cannot be used with --from-stdin",
            file=sys.stderr,
        )
        sys.exit(32)
    summary = fix_files(
        linter,
        linter.config.files,
        _allowed_applicabilities(linter.config.unsafe_fixes),
        write=not linter.config.fix_diff,
    )
    _report_fix_summary(summary, written=not linter.config.fix_diff)
    if linter.config.fix_diff:
        for path, fixed_source in summary.fixed_sources.items():
            print(
                unified_diff(path, summary.original_sources[path], fixed_source),
                end="",
            )
    return summary


def _print_available_fixes_hint(linter: PyLinter) -> None:
    """Tell the user how to apply the fixes that were not applied."""
    safe = linter._available_fixes[Applicability.SAFE]
    unsafe = linter._available_fixes[Applicability.UNSAFE]
    if linter.config.fix:
        safe = 0
        if linter.config.unsafe_fixes:
            unsafe = 0
    hints = []
    if safe:
        hints.append(f"{safe} fixable with the --fix option")
    if unsafe:
        hints.append(f"{unsafe} more with --fix --unsafe-fixes")
    if hints:
        sys.stdout.flush()
        print(f"Fixes available: {', '.join(hints)}.", file=sys.stderr)


class Run:
    """Helper class to use as main for pylint with 'run(*sys.argv[1:])'."""

    LinterClass = PyLinter
    option_groups = (
        (
            "Commands",
            "Options which are actually commands. Options in this \
group are mutually exclusive.",
        ),
    )
    _is_pylint_config: ClassVar[bool] = False
    """Boolean whether or not this is a 'pylint-config' run.

    Used by _PylintConfigRun to make the 'pylint-config' command work.
    """

    # pylint: disable = too-many-statements, too-many-branches
    def __init__(
        self,
        args: Sequence[str],
        reporter: BaseReporter | None = None,
        exit: bool = True,  # pylint: disable=redefined-builtin
    ) -> None:
        positional_args: Sequence[str] = ()
        if "--" in args:
            separator_index = args.index("--")
            positional_args = args[separator_index + 1 :]
            args = args[:separator_index]

        # Immediately exit if user asks for version
        if "--version" in args:
            print(full_version)
            sys.exit(0)

        self._rcfile: str | None = None
        self._output: str | None = None
        self._plugins: list[str] = []
        self.verbose: bool = False

        # Pre-process certain options and remove them from args list
        try:
            args = _preprocess_options(self, args)
        except ArgumentPreprocessingError as ex:
            print(ex, file=sys.stderr)
            sys.exit(32)

        # Determine configuration file
        rcfile_is_explicit = self._rcfile is not None
        if self._rcfile is None:
            default_file = next(config.find_default_config_files(), None)
            if default_file:
                self._rcfile = str(default_file)

        self.linter = linter = self.LinterClass(
            _make_run_options(self),
            option_groups=self.option_groups,
        )
        if reporter is None and not self._output:
            linter._color_env = _read_color_env()
        # register standard checkers
        linter.load_default_plugins()
        # load command line plugins
        linter.load_plugin_modules(self._plugins)

        # Register the options needed for 'pylint-config'
        # By not registering them by default they don't show up in the normal usage message
        if self._is_pylint_config:
            _register_generate_config_options(linter._arg_parser)

        _config_initialization(
            linter,
            args,
            reporter,
            config_file=self._rcfile,
            verbose_mode=self.verbose,
            positional_args=positional_args,
            config_file_is_explicit=rcfile_is_explicit,
        )
        # Without --output-format the default reporter never went through
        # _load_reporters, which handles NO_COLOR / FORCE_COLOR otherwise
        if not isinstance(linter.reporter, MultiReporter):
            stdout_reporter = _handle_force_color_no_color(
                linter.reporter,
                no_color=linter._color_env[0],
                force_color=linter._color_env[1],
                explicit_format=False,
            )
            if stdout_reporter is not linter.reporter:
                linter.set_reporter(stdout_reporter)

        # Handle the 'pylint-config' command
        if self._is_pylint_config:
            warnings.warn(
                "NOTE: The 'pylint-config' command is experimental and usage can change",
                UserWarning,
                stacklevel=2,
            )
            code = _handle_pylint_config_commands(linter)
            if exit:
                sys.exit(code)
            return

        # Display help if there are no files to lint or only internal checks enabled (`--disable=all`)
        disable_all_msg_set = {msg.symbol for msg in linter.msgs_store.messages} - {
            msg[1] for msg in linter.default_enabled_messages.values()
        }
        if not linter.config.files or (
            len(linter.config.enable) == 0
            and set(linter.config.disable) == disable_all_msg_set
        ):
            print("No files to lint: exiting.")
            sys.exit(32)

        if linter.config.jobs < 0:
            print(
                f"Jobs number ({linter.config.jobs}) should be greater than or equal to 0",
                file=sys.stderr,
            )
            sys.exit(32)
        if linter.config.jobs == 0:
            linter.config.jobs = _cpu_count()
        # Only check that multiprocessing works when it will be used, creating
        # an executor has a cost.
        if linter.config.jobs > 1 and not linter.config.from_stdin:
            try:
                # pylint: disable-next=import-outside-toplevel
                from concurrent.futures import ProcessPoolExecutor

                # Raises if the platform lacks working semaphores, or if a
                # sandbox denies reading the semaphore limit (PermissionError).
                with ProcessPoolExecutor(max_workers=1):
                    pass
            except (ImportError, NotImplementedError, OSError) as exc:
                print(
                    f"Multiprocessing is not available ({exc}), "
                    "fallback to single process",
                    file=sys.stderr,
                )
                linter.set_option("jobs", 1)

        if linter.config.fix or linter.config.fix_diff:
            summary = _fix_files_and_report(linter)
            if linter.config.fix_diff:
                if exit:
                    sys.exit(1 if summary.fixed_sources else 0)
                return

        if self._output:
            try:
                with open(self._output, "w", encoding="utf-8") as output:
                    linter.reporter.out = output
                    linter.check(linter.config.files)
                    score_value = linter.generate_reports(verbose=self.verbose)
            except OSError as ex:
                print(ex, file=sys.stderr)
                sys.exit(32)
        else:
            linter.check(linter.config.files)
            score_value = linter.generate_reports(verbose=self.verbose)
        _print_available_fixes_hint(linter)
        if linter.config.clear_cache_post_run:
            clear_lru_caches()
            MANAGER.clear_cache()

        if exit:
            if linter.config.exit_zero:
                sys.exit(0)
            elif linter.any_fail_on_issues():
                # We need to make sure we return a failing exit code in this case.
                # So we use self.linter.msg_status if that is non-zero, otherwise we just return 1.
                sys.exit(self.linter.msg_status or 1)
            elif score_value is not None:
                if score_value >= linter.config.fail_under:
                    sys.exit(0)
                else:
                    # We need to make sure we return a failing exit code in this case.
                    # So we use self.linter.msg_status if that is non-zero, otherwise we just return 1.
                    sys.exit(self.linter.msg_status or 1)
            else:
                sys.exit(self.linter.msg_status)


class _PylintConfigRun(Run):
    """A private wrapper for the 'pylint-config' command."""

    _is_pylint_config: ClassVar[bool] = True
    """Boolean whether or not this is a 'pylint-config' run.

    Used by _PylintConfigRun to make the 'pylint-config' command work.
    """
