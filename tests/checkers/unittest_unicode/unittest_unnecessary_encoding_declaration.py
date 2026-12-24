# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from __future__ import annotations

import io
from typing import cast

import pytest
from astroid import nodes

import pylint.checkers.unicode
import pylint.interfaces
import pylint.testutils

from . import FakeNode


class TestFindEncodingDeclaration:
    """Tests for the _find_encoding_declaration helper."""

    @pytest.mark.parametrize(
        "content, expected",
        [
            pytest.param(b"# coding: utf-8", ("utf-8", 1), id="line_1"),
            pytest.param(b"# -*- coding: utf-8 -*-", ("utf-8", 1), id="line_1_emacs"),
            pytest.param(
                b"#!/usr/bin/env python\n# coding: utf-8",
                ("utf-8", 2),
                id="line_2_after_shebang",
            ),
            pytest.param(b"# coding: utf8", ("utf-8", 1), id="alias_utf8"),
            pytest.param(b"# coding: utf_8", ("utf-8", 1), id="alias_utf_8"),
            pytest.param(b"# coding: UTF-8", ("utf-8", 1), id="alias_uppercase"),
            pytest.param(b"# coding: utf-8-sig", ("utf-8", 1), id="alias_utf_8_sig"),
            pytest.param(b"# coding: latin-1", ("iso8859-1", 1), id="latin_1"),
            pytest.param(b"# coding: lala", ("lala", 1), id="unknown_codec"),
            pytest.param(b"# nothing to see here", None, id="no_declaration"),
            pytest.param(
                b"# coding: utf-8\n# coding: latin-1", ("utf-8", 1), id="only_first"
            ),
            pytest.param(
                b"# a comment\n# coding: utf-8", ("utf-8", 2), id="line_2_after_comment"
            ),
            pytest.param(b"\n# coding: utf-8", ("utf-8", 2), id="line_2_after_blank"),
            pytest.param(b"x = 1\n# coding: utf-8", None, id="line_2_after_code"),
            pytest.param(b'"""doc"""\n# coding: utf-8', None, id="line_2_after_string"),
            pytest.param(b"", None, id="empty_stream"),
            pytest.param(b"# only one line", None, id="single_line"),
            pytest.param(b"\n\n# coding: utf-8", None, id="declaration_on_line_3"),
        ],
    )
    def test_find_encoding_declaration(
        self, content: bytes, expected: tuple[str, int] | None
    ) -> None:
        assert (
            pylint.checkers.unicode._find_encoding_declaration(io.BytesIO(content))
            == expected
        )


class TestUnnecessaryEncodingDeclaration(pylint.testutils.CheckerTestCase):
    CHECKER_CLASS = pylint.checkers.unicode.UnicodeChecker
    checker: pylint.checkers.unicode.UnicodeChecker

    @pytest.mark.parametrize(
        "content, line",
        [
            pytest.param(b"# coding: utf-8\nx = 1\n", 1, id="line_1"),
            pytest.param(
                b"#!/usr/bin/env python\n# coding: utf-8\nx = 1\n",
                2,
                id="line_2_after_shebang",
            ),
        ],
    )
    def test_utf8_declaration_is_reported(self, content: bytes, line: int) -> None:
        module = FakeNode(content)
        with self.assertAddsMessages(
            pylint.testutils.MessageTest(
                msg_id="unnecessary-encoding-declaration",
                confidence=pylint.interfaces.HIGH,
                line=line,
                end_line=line,
                col_offset=None,
                end_col_offset=None,
            ),
        ):
            self.checker.process_module(cast(nodes.Module, module))

    @pytest.mark.parametrize(
        "content, expected_msgs",
        [
            pytest.param(b"x = 1\n", (), id="no_declaration"),
            pytest.param(
                b"# coding: latin-1\nx = 1\n",
                (
                    pylint.testutils.MessageTest(
                        msg_id="bad-file-encoding",
                        confidence=pylint.interfaces.HIGH,
                        line=1,
                        end_line=1,
                        col_offset=None,
                        end_col_offset=None,
                    ),
                ),
                id="latin_1",
            ),
            pytest.param(
                b"# coding: ascii\nx = 1\n",
                (
                    pylint.testutils.MessageTest(
                        msg_id="bad-file-encoding",
                        confidence=pylint.interfaces.HIGH,
                        line=1,
                        end_line=1,
                        col_offset=None,
                        end_col_offset=None,
                    ),
                ),
                id="ascii",
            ),
            pytest.param(
                b"\xef\xbb\xbf# a comment\nx = 1\n",
                (),
                id="utf_8_bom_without_declaration",
            ),
        ],
    )
    def test_no_unnecessary_declaration_reported(
        self, content: bytes, expected_msgs: tuple[pylint.testutils.MessageTest, ...]
    ) -> None:
        module = FakeNode(content)
        with self.assertAddsMessages(*expected_msgs):
            self.checker.process_module(cast(nodes.Module, module))

    def test_short_stream(self) -> None:
        """A file with only one line must not emit anything."""
        module = FakeNode(b"x = 1")
        with self.assertAddsMessages():
            self.checker.process_module(cast(nodes.Module, module))
