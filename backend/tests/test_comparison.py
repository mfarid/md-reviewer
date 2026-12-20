import pytest

from reviews.comparison import Structure, compare
from reviews.markdown import index_source


def parse(source):
    title, rows = index_source(source, "")
    return title, Structure(source, [(a, b) for _, a, b in rows])


def report(before, after):
    title, old = parse(before)
    new_title, new = parse(after)
    return compare(old, new, title, new_title, set(range(len(old.units))))


def test_reversal_and_insertion():
    a, b, c = "## A\n1\n", "## [B] B\n2\n", "## C\n3\n"
    changes = report(a+b+c, "## New\nX\n"+a+b+c)["sections"]
    assert [s["inherited"] for s in changes] == [False, True, True, True]
    assert not any(s["moved"] for s in changes)
    changes = report(a+b+c, c+b+a)["sections"]
    assert all(s["moved"] and not s["inherited"] for s in changes)
    assert not any(s["changed"] for s in changes)


def test_ids_and_ambiguous_paths():
    one = "## [X] Same\n1\n"
    two = "## [Y] Same\n1\n"
    plain = "## Same\n1\n"
    for before, after in [(one, two), (one, plain), (plain, one), (one+one, one),
                          (one, one+one), (plain+plain, plain), (plain, plain+plain)]:
        result = report(before, after)
        assert result["removed"] and all(s["previous"] is None for s in result["sections"])
    assert report(one, one+one)["duplicate_ids"] == ["X"]
    rename = report(one, one.replace("Same", "Different"))["sections"][0]
    assert rename["previous"] == 0 and rename["changed"] and not rename["inherited"]


def test_precise_slices_and_depth():
    code = "# Title\n## [C] Code\n```\n   x = 1  \n```\n"
    assert report(code, code.replace("\n", "\r\n"))["sections"][0]["inherited"]
    for changed in [code[:-1], code.replace("   x", "  x"), code.replace("1  ", "1 "), code.replace("1", "2")]:
        assert report(code, changed)["sections"][0]["changed"]
    assert report(code, code.replace("## ", "### "))["sections"][0]["moved"]
    assert report(code, code.replace("Title", "New"))["title_changed"]
    assert report("# T\n## A\nX", "# T\n### A\nX")["removed"] == [0]


@pytest.mark.parametrize("revised, expected", [
    ("## A\nOther\n\nRepeated\n", 3),
    ("## A\nMore: Repeated and more.", 1),
    ("## A\nRepeated, Repeated", None),
    ("## A\nOther\n\nRepeated\n\nAfter\n\nBefore\n\nRepeated\n\nAfter", 9),
    ("## A\nBefore\n\nRepeated\n\nAfter\n\nBefore\n\nRepeated\n\nAfter", None),
    ("## A\nChanged\n\n## B\nRepeated", None),
])
def test_quote_context(revised, expected):
    _, old = parse("## A\nBefore\n\nRepeated\n\nAfter")
    _, new = parse(revised)
    assert new.locate(0, old, 3) == expected
