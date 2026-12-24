# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Import order when a project isort config adds a section."""

from __future__ import annotations

import os
from pathlib import Path

import astroid
import pytest

from pylint.checkers import imports
from pylint.testutils import CheckerTestCase, GenericTestReporter
from pylint.testutils._run import _Run as Run

# Split the isort name for the third-party section to avoid a spelling warning.
THIRD_PARTY = "THIRD" + "PARTY"

CUSTOM_SECTIONS = f"""\
[settings]
sections = FUTURE,STDLIB,PLATFORMS,{THIRD_PARTY},FIRSTPARTY,LOCALFOLDER
known_platforms = ecosys.interfaces
known_first_party = ecosys.projectlocal,other_local_thing
"""

SORTED_SOURCE = """\
from ecosys.interfaces import A

import third_party_package

from ecosys.projectlocal import B
"""


OMITTED_THIRDPARTY = """\
[settings]
sections = FUTURE,STDLIB,PROJECT,FIRSTPARTY,LOCALFOLDER
known_project = company.project
"""

BARE_FIXTURE = """\
from ecosys.interfaces import A

import third_party_package

from ecosys.projectlocal import B
"""


def _write_project(
    tmp_path: Path,
    source: str,
    *,
    isort_cfg: str | None = CUSTOM_SECTIONS,
    pylintrc: str = "[MAIN]\npersistent=no\n",
    create_packages: bool = True,
) -> Path:
    root = tmp_path / "proj"
    if create_packages:
        for package in ("ecosys", "ecosys/interfaces", "ecosys/projectlocal"):
            (root / package).mkdir(parents=True)
            (root / package / "__init__.py").write_text("", encoding="utf-8")
    else:
        root.mkdir(parents=True)
    (root / "demo.py").write_text(source, encoding="utf-8")
    (root / "pylintrc").write_text(pylintrc, encoding="utf-8")
    if isort_cfg is not None:
        (root / ".isort.cfg").write_text(isort_cfg, encoding="utf-8")
    return root / "demo.py"


def _messages(monkeypatch: pytest.MonkeyPatch, path: Path) -> list[tuple[str, str]]:
    monkeypatch.chdir(path.parent)
    reporter = GenericTestReporter()
    Run(
        [
            str(path),
            "--rcfile",
            str(path.parent / "pylintrc"),
            "--disable=all",
            "--enable=wrong-import-order,ungrouped-imports",
        ],
        reporter=reporter,
        exit=False,
    )
    return [(message.symbol, message.msg) for message in reporter.messages]


def test_custom_sections_accept_isort_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(tmp_path, SORTED_SOURCE)
    assert _messages(monkeypatch, path) == []


@pytest.mark.parametrize(
    "skipped",
    [
        "from ecosys.interfaces import A  # isort:skip\n",
        "from ecosys.interfaces import A  # isort: skip\n",
        "from ecosys.interfaces import (\n    A,\n)  # isort: skip\n",
    ],
)
def test_custom_sections_respect_isort_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, skipped: str
) -> None:
    path = _write_project(tmp_path, f"import third_party_package\n{skipped}import os\n")
    assert _messages(monkeypatch, path) == []


def test_all_custom_section_imports_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "import third_party_package  # isort: skip\n"
        "from ecosys.interfaces import A  # isort:skip\n",
    )
    assert _messages(monkeypatch, path) == []


def test_custom_sections_restart_after_type_checking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from typing import TYPE_CHECKING\n"
        "from ecosys.projectlocal import B\n"
        "if TYPE_CHECKING:\n"
        "    import other_local_thing\n"
        "from ecosys.interfaces import A\n"
        "from ecosys.projectlocal import C\n",
    )
    assert _messages(monkeypatch, path) == []


@pytest.mark.parametrize(
    "suffix", ["", "  # isort: skipped", "; note = '# isort: skip'"]
)
def test_custom_sections_check_order_within_new_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, suffix: str
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.projectlocal import B\n"
        "setup()\n"
        "import third_party_package\n\n"
        "# A comment and a blank line do not end the block.\n"
        f"from ecosys.interfaces import A{suffix}\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'platforms import "ecosys.interfaces.A" should be placed before '
            'third party import "third_party_package"',
        )
    ]


def test_default_sections_still_flag_split_namespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(tmp_path, SORTED_SOURCE, isort_cfg=None)
    symbols = [symbol for symbol, _ in _messages(monkeypatch, path)]
    assert symbols == ["wrong-import-order", "ungrouped-imports"]


def test_default_section_list_in_isort_cfg_keeps_pylint_behavior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        SORTED_SOURCE,
        isort_cfg=(
            "[settings]\n"
            f"sections = FUTURE,STDLIB,{THIRD_PARTY},FIRSTPARTY,LOCALFOLDER\n"
            "known_first_party = ecosys.projectlocal\n"
        ),
    )
    symbols = [symbol for symbol, _ in _messages(monkeypatch, path)]
    assert symbols == ["wrong-import-order", "ungrouped-imports"]


def test_platforms_import_after_third_party(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "import third_party_package\nfrom ecosys.interfaces import A\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'platforms import "ecosys.interfaces.A" should be placed before '
            'third party import "third_party_package"',
        )
    ]


def test_third_party_after_first_party(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.projectlocal import B\nimport third_party_package\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'third party import "third_party_package" should be placed before '
            'first party import "ecosys.projectlocal.B"',
        )
    ]


def test_third_party_after_two_first_party_imports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.projectlocal import B\n"
        "from ecosys.projectlocal import C\n"
        "import third_party_package\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'third party import "third_party_package" should be placed before '
            'first party imports "ecosys.projectlocal.B", "ecosys.projectlocal.C"',
        )
    ]


def test_standard_import_lists_each_later_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.interfaces import A\n"
        "import third_party_package\n"
        "from ecosys.projectlocal import B\n"
        "import os\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'standard import "os" should be placed before '
            'platforms import "ecosys.interfaces.A", '
            'third party import "third_party_package", and '
            'first party import "ecosys.projectlocal.B"',
        )
    ]


def test_standard_import_before_two_sections(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.interfaces import A\n"
        "from ecosys.projectlocal import B\n"
        "import os\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'standard import "os" should be placed before '
            'platforms import "ecosys.interfaces.A" and '
            'first party import "ecosys.projectlocal.B"',
        )
    ]


def test_same_label_from_future_and_stdlib_is_one_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from __future__ import annotations\n"
        "import os\n"
        "from ecosys.interfaces import A\n",
        isort_cfg=(
            "[settings]\n"
            f"sections = PLATFORMS,FUTURE,STDLIB,{THIRD_PARTY},FIRSTPARTY,LOCALFOLDER\n"
            "known_platforms = ecosys.interfaces\n"
            "known_first_party = ecosys.projectlocal\n"
        ),
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'platforms import "ecosys.interfaces.A" should be placed before '
            'standard imports "__future__.annotations", "os"',
        )
    ]


def test_ungrouped_within_one_custom_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.projectlocal import A\n"
        "import other_local_thing\n"
        "from ecosys.projectlocal import B\n",
    )
    assert _messages(monkeypatch, path) == [
        ("ungrouped-imports", "Imports from package ecosys are not grouped")
    ]


def test_relative_import_uses_the_local_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.interfaces import A\n"
        "import third_party_package\n"
        "from ecosys.projectlocal import B\n"
        "from . import helper\n",
    )
    assert _messages(monkeypatch, path) == []


def test_nested_import_is_not_an_order_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "import third_party_package\n"
        "def load():\n"
        "    from ecosys.interfaces import A\n",
    )
    assert _messages(monkeypatch, path) == []


def test_disabled_wrong_import_order_is_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "import third_party_package\n"
        "from ecosys.interfaces import A  # pylint: disable=wrong-import-order\n",
    )
    assert _messages(monkeypatch, path) == []


def test_fallback_import_is_not_an_order_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "try:\n"
        "    from ecosys.projectlocal import Alpha\n"
        "except ImportError:\n"
        "    import os\n",
    )
    assert _messages(monkeypatch, path) == []


def test_pylint_known_first_party_is_added_to_isort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "import third_party_package\nfrom ecosys.interfaces import A\n",
        pylintrc="[MAIN]\npersistent=no\n[IMPORTS]\nknown-first-party=third_party_package\n",
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'platforms import "ecosys.interfaces.A" should be placed before '
            'first party import "third_party_package"',
        )
    ]


def test_omitted_thirdparty_section_does_not_crash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        BARE_FIXTURE,
        isort_cfg=OMITTED_THIRDPARTY,
        create_packages=False,
    )
    assert _messages(monkeypatch, path) == []


def test_omitted_section_import_is_not_given_a_rank(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "from ecosys.projectlocal import B\nimport third_party_package\nimport os\n",
        isort_cfg=OMITTED_THIRDPARTY + "known_first_party = ecosys.projectlocal\n",
        create_packages=False,
    )
    assert _messages(monkeypatch, path) == [
        (
            "wrong-import-order",
            'standard import "os" should be placed before '
            'first party import "ecosys.projectlocal.B"',
        )
    ]


def test_later_omitted_section_import_is_not_flagged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write_project(
        tmp_path,
        "import os\nfrom ecosys.projectlocal import B\nimport third_party_package\n",
        isort_cfg=OMITTED_THIRDPARTY + "known_first_party = ecosys.projectlocal\n",
        create_packages=False,
    )
    assert _messages(monkeypatch, path) == []


class TestIsortConfig(CheckerTestCase):
    CHECKER_CLASS = imports.ImportsChecker

    def test_module_without_a_file_uses_pylint_sections(self) -> None:
        module = astroid.parse("import os")
        assert not os.path.isfile(module.file)
        parsed_config = self.checker._isort_config_for_module(module)
        module.file = None
        missing_config = self.checker._isort_config_for_module(module)
        assert (
            tuple(parsed_config.sections)
            == tuple(missing_config.sections)
            == (
                "FUTURE",
                "STDLIB",
                THIRD_PARTY,
                "FIRSTPARTY",
                "LOCALFOLDER",
            )
        )

    def test_config_reuse_is_limited_to_one_directory_and_run(
        self, tmp_path: Path
    ) -> None:
        path = _write_project(tmp_path, SORTED_SOURCE)
        sibling = path.with_name("sibling.py")
        sibling.touch()
        nested = _write_project(
            path.parent, SORTED_SOURCE, isort_cfg=OMITTED_THIRDPARTY
        )
        module = astroid.parse(SORTED_SOURCE)
        module.file = str(path)
        first = self.checker._isort_config_for_module(module)
        assert "PLATFORMS" in first.sections
        module.file = str(sibling)
        assert self.checker._isort_config_for_module(module) is first
        module.file = str(nested)
        assert "PROJECT" in self.checker._isort_config_for_module(module).sections

        path.with_name(".isort.cfg").write_text(OMITTED_THIRDPARTY, encoding="utf-8")
        self.checker.open()
        module.file = str(path)
        assert "PROJECT" in self.checker._isort_config_for_module(module).sections
