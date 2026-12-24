# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Puts the check_parallel system under test."""

# pylint: disable=protected-access,missing-function-docstring

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures.process import BrokenProcessPool, ProcessPoolExecutor
from pathlib import Path
from pickle import PickleError
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import patch

import dill
import pytest

import pylint.interfaces
import pylint.lint.parallel
from pylint.checkers import BaseRawFileChecker
from pylint.checkers.imports import ImportsChecker
from pylint.config.config_initialization import _config_initialization
from pylint.extensions.while_used import WhileChecker
from pylint.lint import PyLinter, Run, augmented_sys_path
from pylint.lint.parallel import _worker_check_single_file as worker_check_single_file
from pylint.lint.parallel import _worker_initialize as worker_initialize
from pylint.lint.parallel import check_parallel
from pylint.reporters.progress_reporters import ProgressReporter
from pylint.testutils import GenericTestReporter as Reporter
from pylint.testutils.utils import _test_cwd
from pylint.typing import FileItem
from pylint.utils import LinterStats, ModuleStats

if TYPE_CHECKING:
    from unittest.mock import MagicMock

    from astroid import nodes


def _gen_file_data(idx: int = 0) -> FileItem:
    """Generates a file to use as a stream."""
    filepath = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "input", "similar1")
    )
    return FileItem(
        f"--test-file_data-name-{idx}--",
        filepath,
        f"--test-file_data-modname-{idx}--",
    )


def _gen_file_datas(count: int = 1) -> list[FileItem]:
    return [_gen_file_data(idx) for idx in range(count)]


class SequentialTestChecker(BaseRawFileChecker):
    """A checker that does not need to consolidate data across run invocations."""

    name = "sequential-checker"
    test_data = "sequential"
    msgs = {
        "R9999": (
            "Test",
            "sequential-test-check",
            "Some helpful text.",
        )
    }

    def __init__(self, linter: PyLinter) -> None:
        super().__init__(linter)
        self.data: list[str] = []
        self.linter = linter

    def process_module(self, node: nodes.Module) -> None:
        """Called once per stream/file/astroid object."""
        # record the number of invocations with the data object
        record = self.test_data + str(len(self.data))
        self.data.append(record)


class ParallelTestChecker(BaseRawFileChecker):
    """A checker that does need to consolidate data.

    To simulate the need to consolidate data, this checker only
    reports a message for pairs of files.

    On non-parallel builds: it works on all the files in a single run.

    On parallel builds: ``lint.parallel`` calls ``open`` once per file.

    So if files are treated by separate processes, no messages will be
    raised from the individual process, all messages will be raised
    from reduce_map_data.
    """

    name = "parallel-checker"
    test_data = "parallel"
    msgs = {
        "R9999": (
            "Test %s",
            "parallel-test-check",
            "Some helpful text.",
        )
    }

    def __init__(self, linter: PyLinter) -> None:
        super().__init__(linter)
        self.data: list[str] = []
        self.linter = linter

    def open(self) -> None:
        """Init the checkers: reset statistics information."""
        self.linter.stats.reset_node_count()
        self.data = []

    def close(self) -> None:
        for _ in self.data[1::2]:  # Work on pairs of files, see class docstring.
            self.add_message("R9999", args=("From process_module, two files seen.",))

    def get_map_data(self) -> list[str]:
        return self.data

    def reduce_map_data(self, linter: PyLinter, data: list[list[str]]) -> None:
        recombined = type(self)(linter)
        recombined.open()
        aggregated = []
        for d in data:
            aggregated.extend(d)
        for _ in aggregated[1::2]:  # Work on pairs of files, see class docstring.
            self.add_message("R9999", args=("From reduce_map_data",))
        recombined.close()

    def process_module(self, node: nodes.Module) -> None:
        """Called once per stream/file/astroid object."""
        # record the number of invocations with the data object
        record = self.test_data + str(len(self.data))
        self.data.append(record)


class ExtraSequentialTestChecker(SequentialTestChecker):
    """A checker that does not need to consolidate data across run invocations."""

    name = "extra-sequential-checker"
    test_data = "extra-sequential"


class ExtraParallelTestChecker(ParallelTestChecker):
    """A checker that does need to consolidate data across run invocations."""

    name = "extra-parallel-checker"
    test_data = "extra-parallel"


class ThirdSequentialTestChecker(SequentialTestChecker):
    """A checker that does not need to consolidate data across run invocations."""

    name = "third-sequential-checker"
    test_data = "third-sequential"


class ThirdParallelTestChecker(ParallelTestChecker):
    """A checker that does need to consolidate data across run invocations."""

    name = "third-parallel-checker"
    test_data = "third-parallel"


class TestCheckParallelFramework:
    """Tests the check_parallel() function's framework."""

    def setup_class(self) -> None:
        self._prev_global_linter = pylint.lint.parallel._worker_linter

    def teardown_class(self) -> None:
        pylint.lint.parallel._worker_linter = self._prev_global_linter

    def test_worker_initialize(self) -> None:
        linter = PyLinter(reporter=Reporter())
        worker_initialize(linter=dill.dumps(linter))
        assert isinstance(pylint.lint.parallel._worker_linter, type(linter))

    def test_worker_initialize_with_package_paths(self) -> None:
        linter = PyLinter(reporter=Reporter())
        with augmented_sys_path([]):
            worker_initialize(
                linter=dill.dumps(linter), extra_packages_paths=["fake-path"]
            )
            assert "fake-path" in sys.path

    def test_worker_initialize_reregisters_custom_plugins(self) -> None:
        linter = PyLinter(reporter=Reporter())
        linter.load_plugin_modules(["pylint.extensions.private_import"])

        pickled = dill.dumps(linter)
        with patch(
            "pylint.extensions.private_import.register", side_effect=AssertionError
        ):
            with pytest.raises(AssertionError):
                worker_initialize(linter=pickled)

    @pytest.mark.needs_two_cores
    def test_worker_initialize_pickling(self) -> None:
        """Test that we can pickle objects that standard pickling in multiprocessing can't.

        See:
        https://stackoverflow.com/questions/8804830/python-multiprocessing-picklingerror-cant-pickle-type-function
        https://github.com/pylint-dev/pylint/pull/5584
        """
        linter = PyLinter(reporter=Reporter())
        linter.attribute = argparse.ArgumentParser()  # type: ignore[attr-defined]
        with ProcessPoolExecutor(
            max_workers=2, initializer=worker_initialize, initargs=(dill.dumps(linter),)
        ) as executor:
            executor.map(print, [1, 2])

    def test_worker_initialize_custom_plugins(self) -> None:
        """Test plugins are initialized (only once) and messages are set to
        enabled and disabled correctly, after the worker linter is initialized.
        """
        linter = PyLinter(reporter=Reporter())
        linter.load_default_plugins()
        config_data = {
            "load-plugins": (
                "pylint.extensions.code_style,"
                "pylint.extensions.typing,"
                "pylint.checkers.raw_metrics,"  # Custom report
            ),
        }
        config_args = [
            "--enable=consider-using-augmented-assign",
            "--disable=consider-alternative-union-syntax",
        ]
        with patch(
            "pylint.config.config_file_parser._ConfigurationFileParser.parse_config_file",
            return_value=(config_data, config_args),
        ):
            _config_initialization(linter, [])
        assert len(linter._checkers["code_style"]) == 1
        assert len(linter._checkers["typing"]) == 1
        assert len(linter._checkers["metrics"]) == 2
        old_metrics_checker = linter._checkers["metrics"][-1]
        assert len(linter._reports[old_metrics_checker]) == 2
        assert linter.is_message_enabled("consider-using-augmented-assign") is True
        assert (  # default disabled
            linter.is_message_enabled("prefer-typing-namedtuple") is False
        )
        assert linter.is_message_enabled("consider-alternative-union-syntax") is False

        worker_initialize(linter=dill.dumps(linter))
        worker_linter = pylint.lint.parallel._worker_linter
        assert isinstance(worker_linter, PyLinter)
        assert len(worker_linter._registered_dynamic_plugin_checkers) == 3
        assert len(worker_linter._checkers["code_style"]) == 1
        assert len(worker_linter._checkers["typing"]) == 1
        assert len(worker_linter._checkers["metrics"]) == 2
        # The base checker overwrite __eq__ and __hash__ to only compare name and msgs.
        # Thus, while the ids for the metrics checker are different, they have the same
        # hash. That is used as key for the '_reports' dict.
        new_metrics_checker = worker_linter._checkers["metrics"][-1]
        assert id(old_metrics_checker) != id(new_metrics_checker)
        assert old_metrics_checker == new_metrics_checker
        assert len(worker_linter._reports[new_metrics_checker]) == 2
        assert linter.is_message_enabled("consider-using-augmented-assign") is True
        assert (  # default disabled
            linter.is_message_enabled("prefer-typing-namedtuple") is False
        )
        assert linter.is_message_enabled("consider-alternative-union-syntax") is False

    def test_worker_initialize_custom_plugins_from_command_line(self) -> None:
        """Plugins loaded from the command line are not registered twice.

        Same as `test_worker_initialize_custom_plugins`, but the plugins come from
        `--load-plugins`. Those are loaded before the config file (and `init-hook`
        plugins even earlier), so they used to be missing from
        `_registered_dynamic_plugin_checkers`: the worker could not remove them
        and ended up running two instances of every checker.
        """
        linter = PyLinter(reporter=Reporter())
        linter.load_default_plugins()
        linter.load_plugin_modules(
            [
                "pylint.extensions.code_style",
                "pylint.extensions.typing",
                "pylint.checkers.raw_metrics",
            ]
        )
        with patch(
            "pylint.config.config_file_parser._ConfigurationFileParser.parse_config_file",
            return_value=({}, []),
        ):
            _config_initialization(linter, [])
        assert len(linter._registered_dynamic_plugin_checkers) == 3
        assert len(linter._checkers["code_style"]) == 1

        worker_initialize(linter=dill.dumps(linter))
        worker_linter = pylint.lint.parallel._worker_linter
        assert isinstance(worker_linter, PyLinter)
        assert len(worker_linter._registered_dynamic_plugin_checkers) == 3
        assert len(worker_linter._checkers["code_style"]) == 1
        assert len(worker_linter._checkers["typing"]) == 1
        assert len(worker_linter._checkers["metrics"]) == 2

    def test_worker_initialize_plugin_failing_after_registering(self) -> None:
        """A checker registered before the plugin fails to import is not duplicated."""

        def register(linter: PyLinter) -> None:
            linter.register_checker(WhileChecker(linter))
            raise ModuleNotFoundError("missing_dependency")

        linter = PyLinter(reporter=Reporter())
        linter.load_default_plugins()
        with patch(
            "astroid.modutils.load_module_from_name",
            return_value=SimpleNamespace(register=register),
        ):
            linter.load_plugin_modules(["half_installed_plugin"])
            with patch(
                "pylint.config.config_file_parser._ConfigurationFileParser.parse_config_file",
                return_value=({}, []),
            ):
                _config_initialization(linter, [])
            assert len(linter._registered_dynamic_plugin_checkers) == 1

            worker_initialize(linter=dill.dumps(linter))
        worker_linter = pylint.lint.parallel._worker_linter
        assert isinstance(worker_linter, PyLinter)
        assert len(worker_linter._checkers["while_used"]) == 1

    def test_worker_check_single_file_command_line_plugin_message_once(
        self, tmp_path: Path
    ) -> None:
        """A message from a ``--load-plugins`` checker is emitted once by a worker."""
        module = tmp_path / "loop.py"
        module.write_text("while True:\n    pass\n", encoding="utf-8")
        linter = PyLinter(reporter=Reporter())
        linter.load_default_plugins()
        linter.load_plugin_modules(["pylint.extensions.while_used"])
        with patch(
            "pylint.config.config_file_parser._ConfigurationFileParser.parse_config_file",
            return_value=({}, []),
        ):
            _config_initialization(linter, ["--disable=all", "--enable=while-used"])

        worker_initialize(linter=dill.dumps(linter))
        msgs = worker_check_single_file(FileItem("loop", str(module), "loop"))[4]
        assert [msg.symbol for msg in msgs] == ["while-used"]

    def test_worker_initialize_bad_plugin_reported_once(self) -> None:
        """A worker only reports the plugins that the main process could load."""
        linter = PyLinter(reporter=Reporter())
        linter.load_default_plugins()
        linter.set_current_module("Command line or configuration file")
        linter.load_plugin_modules(["missing_plugin", "main_process_only_plugin"])
        linter.load_plugin_configuration()
        # As if an init-hook had made this one importable in the main process
        linter._dynamic_plugins["main_process_only_plugin"] = True

        worker_initialize(linter=dill.dumps(linter))
        worker_linter = pylint.lint.parallel._worker_linter
        assert isinstance(worker_linter, PyLinter)
        messages = worker_linter.reporter.messages
        assert [msg.symbol for msg in messages] == ["bad-plugin-value"]
        assert "main_process_only_plugin" in messages[0].msg

    def test_worker_initialize_configures_plugin_only_workers_can_load(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A plugin that a worker can load is also configured there."""
        linter = PyLinter(reporter=Reporter())
        linter.load_plugin_modules(["worker_only_plugin"])
        (tmp_path / "worker_only_plugin.py").write_text(
            "def register(linter): ...\n"
            "def load_configuration(linter): linter.configured = True\n",
            encoding="utf-8",
        )
        monkeypatch.syspath_prepend(tmp_path)

        worker_initialize(linter=dill.dumps(linter))
        worker_linter = pylint.lint.parallel._worker_linter
        assert isinstance(worker_linter, PyLinter)
        assert worker_linter.configured  # type: ignore[attr-defined]

    def test_worker_check_single_file_uninitialised(self) -> None:
        pylint.lint.parallel._worker_linter = None
        with pytest.raises(  # Objects that do not match the linter interface will fail
            RuntimeError, match="Worker linter not yet initialised"
        ):
            worker_check_single_file(_gen_file_data())

    def test_worker_check_single_file_no_checkers(self) -> None:
        linter = PyLinter(reporter=Reporter())
        worker_initialize(linter=dill.dumps(linter))

        (
            _,  # proc-id
            name,
            _,  # file_path
            _,  # base_name
            msgs,
            stats,
            msg_status,
            _,  # mapreduce_data
        ) = worker_check_single_file(_gen_file_data())
        assert name == "--test-file_data-name-0--"
        assert not msgs
        no_errors_status = 0
        assert no_errors_status == msg_status
        assert {
            "--test-file_data-name-0--": {
                "convention": 0,
                "error": 0,
                "fatal": 0,
                "info": 0,
                "refactor": 0,
                "statement": 18,
                "warning": 0,
            }
        } == stats.by_module
        assert not stats.by_msg
        assert stats.convention == 0
        assert stats.error == 0
        assert stats.fatal == 0
        assert stats.info == 0
        assert stats.refactor == 0
        assert stats.statement == 18
        assert stats.warning == 0

    def test_linter_with_unpickleable_plugins_is_pickleable(self) -> None:
        """The linter needs to be pickle-able in order to be passed between workers."""
        linter = PyLinter(reporter=Reporter())
        # We load an extension that we know is not pickle-safe
        linter.load_plugin_modules(["pylint.extensions.overlapping_exceptions"])
        try:
            dill.dumps(linter)
            # TODO: 4.0: Fix this test by raising this assertion again
            # raise AssertionError(
            #     "Plugins loaded were pickle-safe! This test needs altering"
            # )
        except (KeyError, TypeError, PickleError, NotImplementedError):
            pass

        # And expect this call to make it pickle-able
        linter.load_plugin_configuration()
        try:
            dill.dumps(linter)
        except KeyError as exc:
            raise AssertionError(
                "Cannot pickle linter when using non-pickleable plugin"
            ) from exc

    def test_worker_check_sequential_checker(self) -> None:
        """Same as test_worker_check_single_file_no_checkers with SequentialTestChecker."""
        linter = PyLinter(reporter=Reporter())
        worker_initialize(linter=dill.dumps(linter))

        # Add the only checker we care about in this test
        linter.register_checker(SequentialTestChecker(linter))

        (
            _,  # proc-id
            name,
            _,  # file_path
            _,  # base_name
            msgs,
            stats,
            msg_status,
            _,  # mapreduce_data
        ) = worker_check_single_file(_gen_file_data())

        # Ensure we return the same data as the single_file_no_checkers test
        assert name == "--test-file_data-name-0--"
        assert not msgs
        no_errors_status = 0
        assert no_errors_status == msg_status
        assert {
            "--test-file_data-name-0--": {
                "convention": 0,
                "error": 0,
                "fatal": 0,
                "info": 0,
                "refactor": 0,
                "statement": 18,
                "warning": 0,
            }
        } == stats.by_module
        assert not stats.by_msg
        assert stats.convention == 0
        assert stats.error == 0
        assert stats.fatal == 0
        assert stats.info == 0
        assert stats.refactor == 0
        assert stats.statement == 18
        assert stats.warning == 0


class TestCheckParallel:
    """Tests the check_parallel() function."""

    def test_sequential_checkers_work(self) -> None:
        """Tests original basic types of checker works as expected in -jN.

        This means that a sequential checker should return the same data for a given
        file-stream irrespective of whether it's run in -j1 or -jN
        """
        linter = PyLinter(reporter=Reporter())

        # Add a sequential checker to ensure it records data against some streams
        linter.register_checker(SequentialTestChecker(linter))

        # Create a dummy file, the actual contents of which will be ignored by the
        # register test checkers, but it will trigger at least a single-job to be run.
        single_file_container = _gen_file_datas(count=1)

        # Invoke the lint process in a multi-process way, although we only specify one
        # job.
        check_parallel(
            linter,
            jobs=1,
            files=iter(single_file_container),
        )
        assert len(linter.get_checkers()) == 2, (
            "We should only have the 'main' and 'sequential-checker' "
            "checkers registered"
        )
        assert {
            "--test-file_data-name-0--": {
                "convention": 0,
                "error": 0,
                "fatal": 0,
                "info": 0,
                "refactor": 0,
                "statement": 18,
                "warning": 0,
            }
        } == linter.stats.by_module
        assert not linter.stats.by_msg
        assert linter.stats.convention == 0
        assert linter.stats.error == 0
        assert linter.stats.fatal == 0
        assert linter.stats.info == 0
        assert linter.stats.refactor == 0
        assert linter.stats.statement == 18
        assert linter.stats.warning == 0

        # now run the regular mode of checking files and check that, in this proc, we
        # collect the right data
        filepath = [single_file_container[0][1]]  # get the filepath element
        linter.stats = LinterStats()
        linter.check(filepath)
        assert {
            "input.similar1": {  # module is the only change from previous
                "convention": 0,
                "error": 0,
                "fatal": 0,
                "info": 0,
                "refactor": 0,
                "statement": 18,
                "warning": 0,
            }
        } == linter.stats.by_module
        assert not linter.stats.by_msg
        assert linter.stats.convention == 0
        assert linter.stats.error == 0
        assert linter.stats.fatal == 0
        assert linter.stats.info == 0
        assert linter.stats.refactor == 0
        assert linter.stats.statement == 18
        assert linter.stats.warning == 0

    def test_invoke_single_job(self) -> None:
        """Tests basic checkers functionality using just a single worker.

        This is *not* the same -j1 and does not happen under normal operation
        """
        linter = PyLinter(reporter=Reporter())

        linter.register_checker(SequentialTestChecker(linter))

        # Create a dummy file, the actual contents of which will be ignored by the
        # register test checkers, but it will trigger at least a single-job to be run.
        single_file_container = _gen_file_datas(count=1)

        # Invoke the lint process in a multi-process way, although we only specify one
        # job.
        check_parallel(
            linter,
            jobs=1,
            files=iter(single_file_container),
        )

        assert {
            "--test-file_data-name-0--": {
                "convention": 0,
                "error": 0,
                "fatal": 0,
                "info": 0,
                "refactor": 0,
                "statement": 18,
                "warning": 0,
            }
        } == linter.stats.by_module
        assert not linter.stats.by_msg
        assert linter.stats.convention == 0
        assert linter.stats.error == 0
        assert linter.stats.fatal == 0
        assert linter.stats.info == 0
        assert linter.stats.refactor == 0
        assert linter.stats.statement == 18
        assert linter.stats.warning == 0
        assert linter.msg_status == 0, "We expect a single-file check to exit cleanly"

    @pytest.mark.needs_two_cores
    @pytest.mark.parametrize(
        "num_files,num_jobs,num_checkers",
        [
            (1, 2, 1),
            (1, 2, 2),
            (1, 2, 3),
            (2, 2, 1),
            (2, 2, 2),
            (2, 2, 3),
            (3, 2, 1),
            (3, 2, 2),
            (3, 2, 3),
            (3, 1, 1),
            (3, 1, 2),
            (3, 1, 3),
            (10, 2, 1),
            (10, 2, 2),
            (10, 2, 3),
        ],
    )
    def test_compare_workers_to_single_proc(
        self, num_files: int, num_jobs: int, num_checkers: int
    ) -> None:
        """Compares the 3 key parameters for check_parallel() produces the same results.

        The intent here is to ensure that the check_parallel() operates on each file,
        without ordering issues, irrespective of the number of workers used and the
        number of checkers applied.

        This test becomes more important if we want to change how we parameterize the
        checkers, for example if we aim to batch the files across jobs.
        """
        # define the stats we expect to get back from the runs, these should only vary
        # with the number of files.
        expected_stats = LinterStats(
            by_module={
                f"--test-file_data-name-{idx}--": ModuleStats(
                    convention=0,
                    error=0,
                    fatal=0,
                    info=0,
                    refactor=0,
                    statement=18,
                    warning=0,
                )
                for idx in range(num_files)
            }
        )
        expected_stats.by_msg = {}
        expected_stats.convention = 0
        expected_stats.error = 0
        expected_stats.fatal = 0
        expected_stats.info = 0
        expected_stats.refactor = 0
        expected_stats.statement = 18 * num_files
        expected_stats.warning = 0

        file_infos = _gen_file_datas(num_files)

        progress_reporter = ProgressReporter(is_verbose=False)

        # Loop for single-proc and mult-proc, so we can ensure the same linter-config
        for do_single_proc in range(2):
            linter = PyLinter(reporter=Reporter())

            # Assign between 1 and 3 checkers to the linter, they should not change the
            # results of the lint
            linter.register_checker(SequentialTestChecker(linter))
            if num_checkers > 1:
                linter.register_checker(ExtraSequentialTestChecker(linter))
            if num_checkers > 2:
                linter.register_checker(ThirdSequentialTestChecker(linter))

            if do_single_proc:
                # establish the baseline
                assert (
                    linter.config.jobs == 1
                ), "jobs>1 are ignored when calling _lint_files"
                ast_mapping = linter._get_asts(
                    iter(file_infos), None, progress_reporter
                )
                with linter._astroid_module_checker() as check_astroid_module:
                    linter._lint_files(
                        ast_mapping, check_astroid_module, progress_reporter
                    )
                assert linter.msg_status == 0, "We should not fail the lint"
                stats_single_proc = linter.stats
            else:
                check_parallel(
                    linter,
                    jobs=num_jobs,
                    files=file_infos,
                )
                stats_check_parallel = linter.stats
                assert linter.msg_status == 0, "We should not fail the lint"

        assert str(stats_single_proc) == str(
            stats_check_parallel
        ), "Single-proc and check_parallel() should return the same thing"
        assert str(stats_check_parallel) == str(
            expected_stats
        ), "The lint is returning unexpected results, has something changed?"

    @pytest.mark.needs_two_cores
    @pytest.mark.parametrize(
        "num_files,num_jobs,num_checkers",
        [
            (2, 2, 1),
            (2, 2, 2),
            (2, 2, 3),
            (3, 2, 1),
            (3, 2, 2),
            (3, 2, 3),
            (3, 1, 1),
            (3, 1, 2),
            (3, 1, 3),
            (10, 2, 1),
            (10, 2, 2),
            (10, 2, 3),
        ],
    )
    def test_map_reduce(self, num_files: int, num_jobs: int, num_checkers: int) -> None:
        """Compares the 3 key parameters for check_parallel() produces the same results.

        The intent here is to validate the reduce step: no stats should be lost.

        Checks regression of https://github.com/pylint-dev/pylint/issues/4118
        """
        # define the stats we expect to get back from the runs, these should only vary
        # with the number of files.
        file_infos = _gen_file_datas(num_files)

        # Loop for single-proc and mult-proc, so we can ensure the same linter-config
        for do_single_proc in range(2):
            linter = PyLinter(reporter=Reporter())

            # Assign between 1 and 3 checkers to the linter, they should not change the
            # results of the lint
            linter.register_checker(ParallelTestChecker(linter))
            if num_checkers > 1:
                linter.register_checker(ExtraParallelTestChecker(linter))
            if num_checkers > 2:
                linter.register_checker(ThirdParallelTestChecker(linter))

            progress_reporter = ProgressReporter(is_verbose=False)

            if do_single_proc:
                # establish the baseline
                assert (
                    linter.config.jobs == 1
                ), "jobs>1 are ignored when calling _lint_files"
                ast_mapping = linter._get_asts(
                    iter(file_infos), None, progress_reporter
                )
                with linter._astroid_module_checker() as check_astroid_module:
                    linter._lint_files(
                        ast_mapping, check_astroid_module, progress_reporter
                    )
                stats_single_proc = linter.stats
            else:
                check_parallel(
                    linter,
                    jobs=num_jobs,
                    files=file_infos,
                )
                stats_check_parallel = linter.stats
        # pylint: disable=possibly-used-before-assignment
        assert str(stats_single_proc.by_msg) == str(
            stats_check_parallel.by_msg
        ), "Single-proc and check_parallel() should return the same thing"

    @pytest.mark.timeout(5)
    def test_no_deadlock_due_to_initializer_error(self) -> None:
        """Tests that an error in the initializer for the parallel jobs doesn't
        lead to a deadlock.
        """
        linter = PyLinter(reporter=Reporter())

        linter.register_checker(SequentialTestChecker(linter))

        # Create a dummy file, the actual contents of which will be ignored by the
        # register test checkers, but it will trigger at least a single-job to be run.
        single_file_container = _gen_file_datas(count=1)

        # The error in the initializer should trigger a BrokenProcessPool exception
        with pytest.raises(BrokenProcessPool):
            check_parallel(
                linter,
                jobs=1,
                files=iter(single_file_container),
                # This will trigger an exception in the initializer for the parallel jobs
                # because arguments has to be an Iterable.
                extra_packages_paths=1,  # type: ignore[arg-type]
            )

    @pytest.mark.needs_two_cores
    def test_cyclic_import_parallel(self) -> None:
        tests_dir = Path("tests")
        package_path = Path("input") / "func_w0401_package"
        linter = PyLinter(reporter=Reporter())
        linter.register_checker(ImportsChecker(linter))

        with _test_cwd(tests_dir):
            check_parallel(
                linter,
                jobs=2,
                files=[
                    FileItem(
                        name="input.func_w0401_package.all_the_things",
                        filepath=str(package_path / "all_the_things.py"),
                        modpath="input.func_w0401_package",
                    ),
                    FileItem(
                        name="input.func_w0401_package.thing2",
                        filepath=str(package_path / "thing2.py"),
                        modpath="input.func_w0401_package",
                    ),
                ],
            )

        assert "cyclic-import" in linter.stats.by_msg

    @pytest.mark.needs_two_cores
    @patch("pylint.checkers.imports.ImportsChecker.close")
    def test_cyclic_import_parallel_disabled_globally(self, mock: MagicMock) -> None:
        tests_dir = Path("tests")
        package_path = Path("input") / "func_w0401_package"
        linter = PyLinter(reporter=Reporter())
        linter.register_checker(ImportsChecker(linter))
        linter.disable("cyclic-import")

        with _test_cwd(tests_dir):
            check_parallel(
                linter,
                jobs=2,
                files=[
                    FileItem(
                        name="input.func_w0401_package.all_the_things",
                        filepath=str(package_path / "all_the_things.py"),
                        modpath="input.func_w0401_package",
                    ),
                    FileItem(
                        name="input.func_w0401_package.thing2",
                        filepath=str(package_path / "thing2.py"),
                        modpath="input.func_w0401_package",
                    ),
                ],
            )

        mock.assert_not_called()
        assert "cyclic-import" not in linter.stats.by_msg

    @pytest.mark.needs_two_cores
    def test_cyclic_import_parallel_disabled_locally(self) -> None:
        tests_dir = Path("tests")
        package_path = Path("input") / "func_noerror_cycle"
        linter = PyLinter(reporter=Reporter())
        linter.register_checker(ImportsChecker(linter))

        with _test_cwd(tests_dir):
            check_parallel(
                linter,
                jobs=2,
                files=[
                    FileItem(
                        name="input.func_noerror_cycle.a",
                        filepath=str(package_path / "a.py"),
                        modpath="input.func_noerror_cycle",
                    ),
                    FileItem(
                        name="input.func_noerror_cycle.b",
                        filepath=str(package_path / "b.py"),
                        modpath="input.func_noerror_cycle",
                    ),
                ],
            )

        assert "cyclic-import" not in linter.stats.by_msg

    @pytest.mark.needs_two_cores
    def test_bad_plugin_reported_once(self, tmp_path: Path) -> None:
        """``bad-plugin-value`` is not repeated by the workers."""
        module = tmp_path / "module.py"
        module.write_text('"""Docstring."""\n', encoding="utf-8")
        reporter = Reporter()
        Run(
            ["--load-plugins=missing_plugin", "--jobs=2", str(module)],
            reporter=reporter,
            exit=False,
        )
        assert [msg.symbol for msg in reporter.messages] == ["bad-plugin-value"]

    @pytest.mark.needs_two_cores
    def test_parallel_message_stats_are_not_inflated(self) -> None:
        """The final message report stats must match emitted diagnostics.

        Each worker can process more than one file. The stats returned for a
        worker invocation must therefore be per-file stats, not cumulative
        worker-process stats, otherwise merge_stats() counts messages repeatedly.
        """
        num_files = 10
        linter = PyLinter(reporter=Reporter())
        linter.register_checker(MessageEmittingSequentialTestChecker(linter))

        check_parallel(linter, jobs=2, files=_gen_file_datas(num_files))

        assert len(linter.reporter.messages) == num_files
        assert linter.stats.by_msg == {
            "message-emitting-sequential-test-check": num_files
        }


class MessageEmittingSequentialTestChecker(BaseRawFileChecker):
    """A sequential checker that emits one message per processed module."""

    name = "message-emitting-sequential-checker"
    msgs = {
        "R9998": (
            "Test",
            "message-emitting-sequential-test-check",
            "Some helpful text.",
        )
    }

    def process_module(self, node: nodes.Module) -> None:
        """Emit exactly one message per checked module."""
        self.add_message("R9998")
