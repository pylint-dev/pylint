# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import json
import sys
import warnings
from io import StringIO
from pathlib import Path

from git.repo import Repo

from pylint.lint import Run
from pylint.lint.fixer import preview_fix, read_source
from pylint.message import Message
from pylint.reporters.json_reporter import JSON2Reporter, JSONMessage
from pylint.testutils._primer.comparator import FIX_PREVIEW_KEY
from pylint.testutils._primer.package_to_lint import (
    PRIMER_DIRECTORY_PATH,
    PackageToLint,
)
from pylint.testutils._primer.primer_command import (
    PackageData,
    PackageMessages,
    PrimerCommand,
)
from pylint.testutils._primer.result_cache import (
    get_result_path,
    load_result,
    store_result,
)

GITHUB_CRASH_TEMPLATE_LOCATION = "/home/runner/.cache"
CRASH_TEMPLATE_INTRO = "There is a pre-filled template"


class RunCommand(PrimerCommand):
    @property
    def packages_to_run(self) -> dict[str, PackageToLint]:
        """The packages of the current batch, or all of them without batches."""
        if self.config.batches is None:
            return self.packages
        return dict(
            list(self.packages.items())[self.config.batchIdx :: self.config.batches]
        )

    @property
    def output_path(self) -> Path:
        """The output of 'main' is next to the clones, so git worktrees share it."""
        is_main = self.config.type == "main"
        directory = (
            PRIMER_DIRECTORY_PATH.resolve() if is_main else self.primer_directory
        )
        version = ".".join(str(i) for i in sys.version_info[:2])
        batch = f"_batch{self.config.batchIdx}.txt" if self.config.batches else ""
        return directory / f"output_{version}_{self.config.type}{batch}"

    def run(self) -> None:
        packages: PackageMessages = {}
        fatal_msgs: list[Message] = []
        for package, data in self.packages_to_run.items():
            packages[package], p_fatal_msgs = self._get_result(package, data)
            fatal_msgs += p_fatal_msgs
        print(f"Writing result in {self.output_path}")
        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(packages, f)
        # Assert that a PR run does not introduce new fatal errors
        if self.config.type == "pr":
            plural = "s" if len(fatal_msgs) > 1 else ""
            assert (
                not fatal_msgs
            ), f"We encountered {len(fatal_msgs)} fatal error message{plural} (see log)."

    def _get_result(
        self, package_name: str, data: PackageToLint
    ) -> tuple[PackageData, list[Message]]:
        """Lint the package, unless '--cache' is used and nothing changed."""
        result_path = get_result_path(data) if self.config.cache else None
        if result_path and (stored_result := load_result(result_path)):
            print(f"Reusing the stored result of {package_name}.")
            return stored_result, []
        messages, fatal_msgs = self._lint_package(package_name, data)
        with Repo(data.clone_directory) as repo:
            local_commit = repo.head.object.hexsha
        result = PackageData(commit=local_commit, messages=messages)
        # Fatal errors have to be reported each time. Do not store a result either
        # if the code or the clone changed while linting.
        if result_path and not fatal_msgs and result_path == get_result_path(data):
            store_result(result_path, result)
        return result, fatal_msgs

    @staticmethod
    def _filter_fatal_errors(
        messages: list[JSONMessage],
    ) -> list[Message]:
        """Separate fatal errors so we can report them independently."""
        fatal_msgs: list[Message] = []
        for raw_message in messages:
            message = JSON2Reporter.deserialize(raw_message)
            if message.category == "fatal":
                if GITHUB_CRASH_TEMPLATE_LOCATION in message.msg:
                    # Remove the crash template location if we're running on GitHub.
                    # We were falsely getting "new" errors when the timestamp changed.
                    message.msg = message.msg.rsplit(CRASH_TEMPLATE_INTRO)[0]
                fatal_msgs.append(message)
        return fatal_msgs

    @staticmethod
    def _add_fix_previews(messages: list[JSONMessage]) -> None:
        """Add what the fix of each message does to the code, as a diff.

        The comparison of the runs happens without the code of the packages,
        so the preview is computed now, while it is available.
        """
        sources: dict[str, str] = {}
        for message in messages:
            fix = JSON2Reporter.deserialize(message).fix
            if fix is None:
                continue
            path = message["absolutePath"]
            if path not in sources:
                sources[path], _ = read_source(path)
            message[FIX_PREVIEW_KEY] = preview_fix(sources[path], fix)  # type: ignore[literal-required]

    @staticmethod
    def _print_msgs(msgs: list[Message]) -> str:
        return "\n".join(f"- {JSON2Reporter.serialize(m)}" for m in msgs)

    def _lint_package(
        self, package_name: str, data: PackageToLint
    ) -> tuple[list[JSONMessage], list[Message]]:
        # We want to test all the code we can
        enables = ["--enable-all-extensions", "--enable=all"]
        # Duplicate code takes too long and is relatively safe
        # TODO: Find a way to allow cyclic-import and compare output correctly
        disables = ["--disable=duplicate-code,cyclic-import"]
        additional = ["--clear-cache-post-run=y"]
        arguments = data.pylint_args + enables + disables + additional
        output = StringIO()
        reporter = JSON2Reporter(output)
        print(f"Running 'pylint {', '.join(arguments)}'")
        pylint_exit_code = -1
        try:
            Run(arguments, reporter=reporter)
        except SystemExit as e:
            pylint_exit_code = int(e.code)  # type: ignore[arg-type]
        readable_messages: str = output.getvalue()
        messages: list[JSONMessage] = json.loads(readable_messages)["messages"]
        self._add_fix_previews(messages)
        fatal_msgs: list[Message] = []
        if pylint_exit_code % 2 == 0:
            print(f"Successfully primed {package_name}.")
        else:
            fatal_msgs = self._filter_fatal_errors(messages)
            if fatal_msgs:
                warnings.warn(
                    f"Encountered fatal errors while priming {package_name} !\n"
                    f"{self._print_msgs(fatal_msgs)}\n\n",
                    stacklevel=2,
                )
        return messages, fatal_msgs
