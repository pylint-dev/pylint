# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

from collections.abc import Generator
from contextlib import redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path

import astroid
import pytest
from _pytest.capture import CaptureFixture

from pylint.checkers import symilar
from pylint.checkers.symilar import LineSet, LineSetStartCouple, Symilar
from pylint.lint import PyLinter
from pylint.reporters.ureports.nodes import Section, Table
from pylint.testutils import GenericTestReporter as Reporter
from pylint.utils import LinterStats

INPUT = Path(__file__).parent / ".." / "input"
SIMILAR1 = str(INPUT / "similar1")
SIMILAR2 = str(INPUT / "similar2")
SIMILAR3 = str(INPUT / "similar3")
SIMILAR4 = str(INPUT / "similar4")
SIMILAR5 = str(INPUT / "similar5")
SIMILAR6 = str(INPUT / "similar6")
SIMILAR_CLS_A = str(INPUT / "similar_cls_a.py")
SIMILAR_CLS_B = str(INPUT / "similar_cls_b.py")
EMPTY_FUNCTION_1 = str(INPUT / "similar_empty_func_1.py")
EMPTY_FUNCTION_2 = str(INPUT / "similar_empty_func_2.py")
MULTILINE = str(INPUT / "multiline-import")
HIDE_CODE_WITH_IMPORTS = str(INPUT / "hide_code_with_imports.py")


def test_ignore_comments() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-comments", SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f"""
10 similar lines in 2 files
=={SIMILAR1}:[0:11]
=={SIMILAR2}:[0:11]
   import one
   from two import two
   three
   four
   five
   six
   # A full line comment
   seven
   eight
   nine
   ''' ten
TOTAL lines=62 duplicates=10 percent=16.13
""").strip()


def test_ignore_docstrings() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-docstrings", SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f"""
5 similar lines in 2 files
=={SIMILAR1}:[0:5]
=={SIMILAR2}:[0:5]
   import one
   from two import two
   three
   four
   five

5 similar lines in 2 files
=={SIMILAR1}:[7:15]
=={SIMILAR2}:[7:15]
   seven
   eight
   nine
   ''' ten
   ELEVEN
   twelve '''
   thirteen
   fourteen
TOTAL lines=62 duplicates=10 percent=16.13
""").strip()


def test_ignore_imports() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-imports", SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert output.getvalue().strip() == """
TOTAL lines=62 duplicates=0 percent=0.00
""".strip()


def test_multiline_imports() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([MULTILINE, MULTILINE])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f"""
8 similar lines in 2 files
=={MULTILINE}:[0:8]
=={MULTILINE}:[0:8]
   from foo import (
     bar,
     baz,
     quux,
     quuux,
     quuuux,
     quuuuux,
   )
TOTAL lines=16 duplicates=8 percent=50.00
""").strip()


def test_ignore_multiline_imports() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-imports", MULTILINE, MULTILINE])
    assert ex.value.code == 0
    assert output.getvalue().strip() == """
TOTAL lines=16 duplicates=0 percent=0.00
""".strip()


def test_ignore_signatures_fail() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([SIMILAR5, SIMILAR6])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f'''
9 similar lines in 2 files
=={SIMILAR5}:[7:17]
=={SIMILAR6}:[8:18]
       arg1: int = 3,
       arg2: Class1 = val1,
       arg3: Class2 = func3(val2),
       arg4: int = 4,
       arg5: int = 5
   ) -> Ret1:
       pass

   def example():
       """Valid function definition with docstring only."""

6 similar lines in 2 files
=={SIMILAR5}:[0:6]
=={SIMILAR6}:[1:7]
   @deco1(dval1)
   @deco2(dval2)
   @deco3(
       dval3,
       dval4
   )
TOTAL lines=35 duplicates=15 percent=42.86
''').strip()


def test_ignore_signatures_pass() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-signatures", SIMILAR5, SIMILAR6])
    assert ex.value.code == 0
    assert output.getvalue().strip() == """
TOTAL lines=35 duplicates=0 percent=0.00
""".strip()


def test_ignore_signatures_class_methods_fail() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([SIMILAR_CLS_B, SIMILAR_CLS_A])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f'''
15 similar lines in 2 files
=={SIMILAR_CLS_A}:[1:18]
=={SIMILAR_CLS_B}:[1:18]
       def parent_method(
           self,
           *,
           a="",
           b=None,
           c=True,
       ):
           """Overridden method example."""

           def _internal_func(
               arg1: int = 1,
               arg2: str = "2",
               arg3: int = 3,
               arg4: bool = True,
           ):
               pass


7 similar lines in 2 files
=={SIMILAR_CLS_A}:[20:27]
=={SIMILAR_CLS_B}:[20:27]
               self,
               *,
               a=None,
               b=False,
               c="",
           ):
               pass
TOTAL lines=54 duplicates=22 percent=40.74
''').strip()


def test_ignore_signatures_class_methods_pass() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-signatures", SIMILAR_CLS_B, SIMILAR_CLS_A])
    assert ex.value.code == 0
    assert output.getvalue().strip() == """
TOTAL lines=54 duplicates=0 percent=0.00
""".strip()


def test_ignore_signatures_empty_functions_fail() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([EMPTY_FUNCTION_1, EMPTY_FUNCTION_2])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f'''
6 similar lines in 2 files
=={EMPTY_FUNCTION_1}:[1:7]
=={EMPTY_FUNCTION_2}:[1:7]
       arg1: int = 1,
       arg2: str = "2",
       arg3: int = 3,
       arg4: bool = True,
   ) -> None:
       """Valid function definition with docstring only."""
TOTAL lines=14 duplicates=6 percent=42.86
''').strip()


def test_ignore_signatures_empty_functions_pass() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-signatures", EMPTY_FUNCTION_1, EMPTY_FUNCTION_2])
    assert ex.value.code == 0
    assert output.getvalue().strip() == """
TOTAL lines=14 duplicates=0 percent=0.00
""".strip()


def test_no_hide_code_with_imports() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-imports"] + 2 * [HIDE_CODE_WITH_IMPORTS])
    assert ex.value.code == 0
    assert "TOTAL lines=32 duplicates=0 percent=0.00" in output.getvalue()


def test_ignore_nothing() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f"""
5 similar lines in 2 files
=={SIMILAR1}:[0:5]
=={SIMILAR2}:[0:5]
   import one
   from two import two
   three
   four
   five
TOTAL lines=62 duplicates=5 percent=8.06
""").strip()


def test_lines_without_meaningful_content_do_not_trigger_similarity() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([SIMILAR3, SIMILAR4])
    assert ex.value.code == 0
    assert output.getvalue().strip() == (f"""
14 similar lines in 2 files
=={SIMILAR3}:[11:25]
=={SIMILAR4}:[11:25]
   b = (
       (
           [
               "Lines 12-25 still trigger a similarity...",
               "...warning, because..."
           ],
           [
               "...even after ignoring lines with only symbols..."
           ],
       ),
       (
           "...there are still 5 similar lines in this code block.",
       )
   )
TOTAL lines=50 duplicates=14 percent=28.00
""").strip()


def test_help() -> None:
    output = StringIO()
    with redirect_stdout(output):
        try:
            symilar.Run(["--help"])
        except SystemExit as ex:
            assert ex.code == 0
        else:
            pytest.fail("not system exit")


def test_no_args(capsys: CaptureFixture) -> None:
    output = StringIO()
    with redirect_stdout(output):
        try:
            symilar.Run([])
        except SystemExit as ex:
            assert ex.code == 2
            out, err = capsys.readouterr()
            assert not out
            assert "the following arguments are required: files" in err
        else:
            pytest.fail("not system exit")


def test_get_map_data() -> None:
    """Tests that a SymilarChecker can return and reduce mapped data."""
    linter = PyLinter(reporter=Reporter())
    # Add a parallel checker to ensure it can map and reduce
    linter.register_checker(symilar.SimilaritiesChecker(linter))
    source_streams = (
        str(INPUT / "similar_lines_a.py"),
        str(INPUT / "similar_lines_b.py"),
    )
    expected_linelists = (
        (
            "def adipiscing(elit):",
            'etiam = "id"',
            'dictum = "purus,"',
            'vitae = "pretium"',
            'neque = "Vivamus"',
            'nec = "ornare"',
            'tortor = "sit"',
            "return etiam, dictum, vitae, neque, nec, tortor",
            "class Amet:",
            "def similar_function_3_lines(self, tellus):",
            "agittis = 10",
            "tellus *= 300",
            "return agittis, tellus",
            "def lorem(self, ipsum):",
            'dolor = "sit"',
            'amet = "consectetur"',
            "return (lorem, dolor, amet)",
            "def similar_function_5_lines(self, similar):",
            "some_var = 10",
            "someother_var *= 300",
            'fusce = "sit"',
            'amet = "tortor"',
            "return some_var, someother_var, fusce, amet",
            'def __init__(self, moleskie, lectus="Mauris", ac="pellentesque"):',
            'metus = "ut"',
            'lobortis = "urna."',
            'Integer = "nisl"',
            '(mauris,) = "interdum"',
            'non = "odio"',
            'semper = "aliquam"',
            'malesuada = "nunc."',
            'iaculis = "dolor"',
            'facilisis = "ultrices"',
            'vitae = "ut."',
            "return (",
            "metus,",
            "lobortis,",
            "Integer,",
            "mauris,",
            "non,",
            "semper,",
            "malesuada,",
            "iaculis,",
            "facilisis,",
            "vitae,",
            ")",
            "def similar_function_3_lines(self, tellus):",
            "agittis = 10",
            "tellus *= 300",
            "return agittis, tellus",
        ),
        (
            "class Nulla:",
            'tortor = "ultrices quis porta in"',
            'sagittis = "ut tellus"',
            "def pulvinar(self, blandit, metus):",
            "egestas = [mauris for mauris in zip(blandit, metus)]",
            "neque = (egestas, blandit)",
            "def similar_function_5_lines(self, similar):",
            "some_var = 10",
            "someother_var *= 300",
            'fusce = "sit"',
            'amet = "tortor"',
            'iaculis = "dolor"',
            "return some_var, someother_var, fusce, amet, iaculis, iaculis",
            "def tortor(self):",
            "ultrices = 2",
            'quis = ultricies * "porta"',
            "return ultricies, quis",
            "class Commodo:",
            "def similar_function_3_lines(self, tellus):",
            "agittis = 10",
            "tellus *= 300",
            'laoreet = "commodo "',
            "return agittis, tellus, laoreet",
        ),
    )

    data = []

    # Manually perform a 'map' type function
    for source_fname in source_streams:
        sim = symilar.SimilaritiesChecker(PyLinter())
        sim.linter.set_option("ignore-imports", False)
        sim.linter.set_option("ignore-signatures", False)
        with open(source_fname, encoding="utf-8") as stream:
            sim.append_stream(source_fname, stream)
        # The map bit, can you tell? ;)
        data.extend(sim.get_map_data())

    assert len(expected_linelists) == len(data)
    for source_fname, expected_lines, lineset_obj in zip(
        source_streams, expected_linelists, data
    ):
        assert source_fname == lineset_obj.name
        # There doesn't seem to be a faster way of doing this, yet.
        lines = (linespec.text for linespec in lineset_obj.stripped_lines)
        assert tuple(expected_lines) == tuple(lines)


def test_set_duplicate_lines_to_zero() -> None:
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--duplicates=0", SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert output.getvalue() == ""


def test_equal_short_form_option() -> None:
    """Regression test for https://github.com/pylint-dev/pylint/issues/9343"""
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["-d=2", SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert "similar lines in" in output.getvalue()


def test_space_short_form_option() -> None:
    """Regression test for https://github.com/pylint-dev/pylint/issues/9343"""
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["-d 2", SIMILAR1, SIMILAR2])
    assert ex.value.code == 0
    assert "similar lines in" in output.getvalue()


def test_bad_short_form_option(capsys: CaptureFixture) -> None:
    """Regression test for https://github.com/pylint-dev/pylint/issues/9343"""
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["-j=0", SIMILAR1, SIMILAR2])
    out, err = capsys.readouterr()
    assert ex.value.code == 2
    assert not out
    assert "unrecognized arguments: -j=0" in err


def test_line_set_start_couple_eq_non_couple() -> None:
    """``LineSetStartCouple.__eq__`` returns ``NotImplemented`` against an
    object that isn't a ``LineSetStartCouple`` so Python falls back to
    reflected comparison.
    """
    couple = LineSetStartCouple(symilar.Index(0), symilar.Index(1))
    assert couple != object()
    # pylint: disable-next=unnecessary-dunder-call
    assert couple.__eq__(object()) is NotImplemented


def test_line_set_dunder_methods() -> None:
    """Cover LineSet ``__str__``, ``__getitem__`` and non-LineSet ``__eq__``."""
    lines = ["a = 1\n", "b = 2\n", "c = 3\n"]
    lineset = LineSet("fake.py", lines)
    assert str(lineset) == "<Lineset for fake.py>"
    assert lineset[0].text == "a = 1"
    assert (lineset == "not a lineset") is False


def test_append_stream_binary_requires_encoding() -> None:
    """``append_stream`` raises ValueError when a binary stream is passed
    without an encoding.
    """
    runner = Symilar()
    with pytest.raises(ValueError):
        runner.append_stream("bin.py", BytesIO(b"a = 1\n"))


def test_report_similarities_builds_table() -> None:
    """``report_similarities`` appends a stats table to the given section."""
    stats = LinterStats()
    stats.reset_duplicated_lines()
    section = Section()
    symilar.report_similarities(section, stats, None)
    assert len(section.children) == 1
    assert isinstance(section.children[0], Table)


def test_process_module_warns_when_current_name_is_none(tmp_path: Path) -> None:
    """``SimilaritiesChecker.process_module`` warns when
    ``linter.current_name`` is None (the deprecated state).
    """
    linter = PyLinter(reporter=Reporter())
    linter.register_checker(symilar.SimilaritiesChecker(linter))
    checker = symilar.SimilaritiesChecker(linter)
    linter.current_name = None  # type: ignore[assignment]
    module_file = tmp_path / "m.py"
    module_file.write_text("a = 1\n")

    module = astroid.parse(module_file.read_text(), module_name="m")
    module.file = str(module_file)
    module.file_bytes = module_file.read_bytes()
    with pytest.warns(DeprecationWarning, match="current_name attribute"):
        checker.process_module(module)


def test_append_stream_unicode_error_yields_empty_lineset(tmp_path: Path) -> None:
    """``append_stream`` swallows ``UnicodeDecodeError`` and treats the file
    as empty rather than crashing.
    """
    bad_file = tmp_path / "bad.py"
    bad_file.write_bytes(b"\xff\xfe\xfa not valid utf-8\n")
    runner = Symilar()
    with bad_file.open("rb") as stream:
        runner.append_stream(str(bad_file), stream, encoding="utf-8")
    assert len(runner.linesets) == 1
    assert runner.linesets[0].stripped_lines == []


def test_hash_bucket_product_limit_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """When a hash bucket's Cartesian product exceeds
    ``_HASH_BUCKET_PRODUCT_LIMIT``, ``_find_common`` falls back to aligned-zip
    pairing. Mock the limit to zero so the fallback path is always taken over
    a file with repeated blocks and verify duplicate detection still reports
    the expected similar lines.

    Regression test for https://github.com/pylint-dev/pylint/pull/10881.
    """
    monkeypatch.setattr(symilar, "_HASH_BUCKET_PRODUCT_LIMIT", 0)
    # Three copies of the same 5-line block produce hash buckets with more
    # than one index, exercising the aligned-zip fallback meaningfully.
    block = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"
    file_a = tmp_path / "a.py"
    file_b = tmp_path / "b.py"
    file_a.write_text(block * 3)
    file_b.write_text(block * 3)

    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([str(file_a), str(file_b)])
    assert ex.value.code == 0
    out = output.getvalue()
    assert "15 similar lines in 2 files" in out
    assert f"=={file_a}:[0:15]" in out
    assert f"=={file_b}:[0:15]" in out


def test_three_identical_files_are_reported_together(tmp_path: Path) -> None:
    block = "def f(a):\n    x = a + 1\n    y = x * 2\n    z = y - 3\n    w = z / 4\n    return w\n"
    paths = []
    for name in ("a.py", "b.py", "c.py"):
        path = tmp_path / name
        path.write_text(block, encoding="utf-8")
        paths.append(str(path))
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(paths)
    assert ex.value.code == 0
    out = output.getvalue()
    assert "6 similar lines in 3 files" in out
    for path in paths:
        assert f"=={path}:[0:6]" in out
    assert "duplicates=12" in out


def test_compute_sims_merges_groups_joined_by_a_later_pair(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pairs (a, b), (c, d) then (b, c) end up as one group of four chunks."""
    linesets = [LineSet(name, ["x = 1\n"]) for name in "abcd"]
    a, b, c, d = linesets

    def fake_iter_sims(_: Symilar) -> Generator[symilar.Commonality]:
        for first, second in ((a, b), (c, d), (b, c)):
            yield symilar.Commonality(
                cmn_lines_nb=5,
                fst_lset=first,
                fst_file_start=symilar.LineNumber(0),
                fst_file_end=symilar.LineNumber(5),
                snd_lset=second,
                snd_file_start=symilar.LineNumber(0),
                snd_file_end=symilar.LineNumber(5),
            )

    monkeypatch.setattr(Symilar, "_iter_sims", fake_iter_sims)
    sims = Symilar()._compute_sims()
    assert len(sims) == 1
    assert sims[0][0] == 5
    assert {lineset for lineset, _, _ in sims[0][1]} == set(linesets)


@pytest.mark.parametrize(
    "source, expected",
    [
        pytest.param(
            'fill = "#ff0000"  # red\n', 'fill = "#ff0000"', id="string-then-comment"
        ),
        pytest.param(
            "url = base + '#anchor'\n", "url = base + '#anchor'", id="single-quotes"
        ),
        pytest.param('label = f"#{index}"\n', 'label = f"#{index}"', id="f-string"),
        pytest.param("total = 1  # one\n", "total = 1", id="plain-comment"),
    ],
)
def test_ignore_comments_keeps_hash_inside_strings(source: str, expected: str) -> None:
    lineset = LineSet("a.py", [source], ignore_comments=True)
    assert [spec.text for spec in lineset.stripped_lines] == [expected]


def test_ignore_comments_keeps_hash_in_multiline_string() -> None:
    lines = ['QUERY = """\n', "SELECT 1 -- #not a comment\n", '"""\n']
    lineset = LineSet("a.py", lines, ignore_comments=True)
    assert lineset.stripped_lines[1].text == "SELECT 1 -- #not a comment"


def test_ignore_comments_falls_back_on_untokenizable_source() -> None:
    lineset = LineSet("a.py", ["x = (  # open\n"], ignore_comments=True)
    assert [spec.text for spec in lineset.stripped_lines] == ["x = ("]


def test_ignore_comments_strings_differing_after_hash_do_not_match(
    tmp_path: Path,
) -> None:
    template = "".join(f'COLOR_{i} = "#{{}}{i}"\n' for i in range(6))
    file_1 = tmp_path / "first.py"
    file_2 = tmp_path / "second.py"
    file_1.write_text(template.replace("{}", "ff000"), encoding="utf-8")
    file_2.write_text(template.replace("{}", "00ff0"), encoding="utf-8")
    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--ignore-comments", str(file_1), str(file_2)])
    assert ex.value.code == 0
    assert "similar lines" not in output.getvalue()


@pytest.mark.parametrize(
    ("encoding", "expected_line"),
    [
        ("cp1252", "   print('caf\xe9 ?')"),
        ("utf-8", "   print('caf\xe9 \U0001f680')"),
    ],
)
def test_report_with_characters_the_output_cannot_encode(
    tmp_path: Path, encoding: str, expected_line: str
) -> None:
    """The report is printed even when stdout cannot encode a duplicated line.

    For example when stdout is redirected on Windows with a code page such as cp1252.
    """
    source = "".join(f"print('caf\xe9 \U0001f680')\nx{i} = {i}\n" for i in range(3))
    first, second = tmp_path / "first.py", tmp_path / "second.py"
    first.write_text(source, encoding="utf-8")
    second.write_text(source, encoding="utf-8")
    buffer = BytesIO()
    output = TextIOWrapper(buffer, encoding=encoding)
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([str(first), str(second)])
    assert ex.value.code == 0
    output.flush()
    report = buffer.getvalue().decode(encoding).splitlines()
    assert "6 similar lines in 2 files" in report
    assert expected_line in report


def test_close_updates_duplicated_lines_stats(tmp_path: Path) -> None:
    """The 'Duplication' report table reads ``stats.duplicated_lines``, so the
    checker must record the duplicated lines found there.
    """
    block = "def f(a):\n    x = a + 1\n    y = x * 2\n    z = y - 3\n    w = z / 4\n    return w\n"
    paths = []
    for name in ("a.py", "b.py"):
        path = tmp_path / name
        path.write_text(block, encoding="utf-8")
        paths.append(str(path))
    linter = PyLinter(reporter=Reporter())
    linter.register_checker(symilar.SimilaritiesChecker(linter))
    linter.check(paths)
    # The function signature is ignored by default: 5 of 12 lines are duplicated.
    assert linter.stats.duplicated_lines["nb_duplicated_lines"] == 5
    assert linter.stats.duplicated_lines["percent_duplicated_lines"] == pytest.approx(
        5 * 100 / 12
    )


def test_scan_self_disabled_by_default(tmp_path: Path) -> None:
    """Same-file duplicates are not reported unless ``--scan-self`` is enabled."""
    block = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"
    file_a = tmp_path / "a.py"
    file_a.write_text(f"{block}sep = 0\n{block}", encoding="utf-8")

    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run([str(file_a)])
    assert ex.value.code == 0
    out = output.getvalue()
    assert "similar lines" not in out
    assert "TOTAL lines=11 duplicates=0 percent=0.00" in out


def test_scan_self_single_file(tmp_path: Path) -> None:
    """``--scan-self`` detects duplicated blocks within a single file and uses singular '1 file'."""
    block = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"
    file_a = tmp_path / "a.py"
    file_a.write_text(f"{block}sep = 0\n{block}", encoding="utf-8")

    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", str(file_a)])
    assert ex.value.code == 0
    out = output.getvalue()
    assert "5 similar lines in 1 file\n" in out
    assert f"=={file_a}:[0:5]" in out
    assert f"=={file_a}:[6:11]" in out
    assert "TOTAL lines=11 duplicates=5" in out


def test_scan_self_multiple_files(tmp_path: Path) -> None:
    """``--scan-self`` merges same-file and cross-file duplicates and reports single-file groups."""
    block = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"
    file_a = tmp_path / "a.py"
    file_b = tmp_path / "b.py"
    file_a.write_text(f"{block}sep_a = 0\n{block}", encoding="utf-8")
    file_b.write_text(f"{block}sep_b = 0\n", encoding="utf-8")

    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", str(file_a), str(file_b)])
    assert ex.value.code == 0
    out = output.getvalue()
    assert "5 similar lines in 2 files\n" in out
    assert f"=={file_a}:[0:5]" in out
    assert f"=={file_a}:[6:11]" in out
    assert f"=={file_b}:[0:5]" in out
    assert "duplicates=10" in out

    # When only one of the multiple files has internal duplication, the group reports "1 file".
    file_b.write_text("unrelated = 42\n", encoding="utf-8")
    output_single_group = StringIO()
    with redirect_stdout(output_single_group), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", str(file_a), str(file_b)])
    assert ex.value.code == 0
    out_single = output_single_group.getvalue()
    assert "5 similar lines in 1 file\n" in out_single
    assert f"=={file_a}:[0:5]" in out_single
    assert f"=={file_a}:[6:11]" in out_single
    assert f"=={file_b}" not in out_single


def test_scan_self_overlapping_repetitive_lines(tmp_path: Path) -> None:
    """Repetitive lines must not match overlapping self-windows."""
    file_10 = tmp_path / "ten.py"
    file_10.write_text("x = 1\n" * 10, encoding="utf-8")

    output = StringIO()
    with redirect_stdout(output), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", str(file_10)])
    assert ex.value.code == 0
    out = output.getvalue()
    # [0:6] and [4:10] overlap and must be skipped; only non-overlapping [0:5] and [5:10] remain.
    assert "6 similar lines" not in out
    assert "5 similar lines in 1 file\n" in out
    assert f"=={file_10}:[0:5]" in out
    assert f"=={file_10}:[5:10]" in out

    file_9 = tmp_path / "nine.py"
    file_9.write_text("x = 1\n" * 9, encoding="utf-8")

    output_9 = StringIO()
    with redirect_stdout(output_9), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", str(file_9)])
    assert ex.value.code == 0
    assert "similar lines" not in output_9.getvalue()


def test_scan_self_min_similarity_lines_boundary(tmp_path: Path) -> None:
    """Same-file detection requires strictly more than ``min_similarity_lines``."""
    four_lines = "a = 1\nb = 2\nc = 3\nd = 4\n"
    file_exact = tmp_path / "exact.py"
    file_exact.write_text(f"{four_lines}sep = 0\n{four_lines}", encoding="utf-8")

    output_exact = StringIO()
    with redirect_stdout(output_exact), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", "--duplicates=4", str(file_exact)])
    assert ex.value.code == 0
    assert "similar lines" not in output_exact.getvalue()

    five_lines = f"{four_lines}e = 5\n"
    file_above = tmp_path / "above.py"
    file_above.write_text(f"{five_lines}sep = 0\n{five_lines}", encoding="utf-8")

    output_above = StringIO()
    with redirect_stdout(output_above), pytest.raises(SystemExit) as ex:
        symilar.Run(["--scan-self", "--duplicates=4", str(file_above)])
    assert ex.value.code == 0
    assert "5 similar lines in 1 file\n" in output_above.getvalue()


def test_get_similarity_report_singular_and_plural_files() -> None:
    """``_get_similarity_report`` formats '1 file' for single-file groups and '2 files' otherwise."""
    runner = Symilar(scan_self=True)
    ls1 = LineSet("one.py", ["a = 1\n"] * 12)
    ls2 = LineSet("two.py", ["b = 2\n"] * 6)
    runner.linesets = [ls1, ls2]

    single_report = runner._get_similarity_report(
        [
            (
                5,
                {
                    (ls1, symilar.LineNumber(0), symilar.LineNumber(5)),
                    (ls1, symilar.LineNumber(6), symilar.LineNumber(11)),
                },
            )
        ]
    )
    assert "5 similar lines in 1 file\n" in single_report

    multi_report = runner._get_similarity_report(
        [
            (
                5,
                {
                    (ls1, symilar.LineNumber(0), symilar.LineNumber(5)),
                    (ls2, symilar.LineNumber(0), symilar.LineNumber(5)),
                },
            )
        ]
    )
    assert "5 similar lines in 2 files\n" in multi_report
