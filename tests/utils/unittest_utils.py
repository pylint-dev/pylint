# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

import io
import tokenize

import astroid

from pylint.utils import utils


def test_tokenize_module_without_source() -> None:
    module = astroid.nodes.Module("no_source", pure_python=False)
    assert not utils.tokenize_module(module)


def test_tokenize_module_with_empty_source() -> None:
    tokens = utils.tokenize_module(astroid.parse(""))
    assert [token.type for token in tokens] == [tokenize.ENCODING, tokenize.ENDMARKER]


def test_decoding_stream_unknown_encoding() -> None:
    """Decoding_stream should fall back to *some* decoding when given an
    unknown encoding.
    """
    binary_io = io.BytesIO(b"foo\nbar")
    stream = utils.decoding_stream(binary_io, "garbage-encoding")
    # should still act like a StreamReader
    ret = stream.readlines()
    assert ret == ["foo\n", "bar"]


def test_decoding_stream_known_encoding() -> None:
    binary_io = io.BytesIO("€".encode("cp1252"))
    stream = utils.decoding_stream(binary_io, "cp1252")
    assert stream.read() == "€"


def test_get_rst_section_escapes_backslashes() -> None:
    """A lone backslash is an escape in reST, so the section doubles it."""
    section = utils.get_rst_section(
        "Section",
        [("indent-string", {"help": r'Usually "\t" (1 tab).'}, None)],
        doc=r"Matches \d+ digits.",
    )
    assert r"Matches \\d+ digits." in section
    assert ':indent-string:\n  Usually "\\\\t" (1 tab).' in section


def test_diff_string() -> None:
    assert utils.diff_string(1.0, 1.0) == "="
    assert utils.diff_string(1.0, 2.0) == "+1.00"
    assert utils.diff_string(2.0, 1.0) == "-1.00"
