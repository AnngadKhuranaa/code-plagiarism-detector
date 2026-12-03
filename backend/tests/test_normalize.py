from detection.normalize import DEDENT, ID, INDENT, LIT, STR, SourceLanguage, normalize
from tests.samples import (
    ORIGINAL_CPP,
    ORIGINAL_PY,
    REFORMATTED_CPP,
    REFORMATTED_PY,
    RENAMED_CPP,
)

PY, CPP = SourceLanguage.PYTHON, SourceLanguage.CPP


def values(source: str, language: SourceLanguage) -> list[str]:
    return [t.value for t in normalize(source, language).tokens]


def test_python_abstracts_identifiers_literals_and_comments() -> None:
    result = normalize("total = add(1, 2.5)  # sum\nlabel = f\"{total}\" + 'x'\n", PY)

    assert [(t.value, t.line) for t in result.tokens] == [
        (ID, 1), ("=", 1), (ID, 1), ("(", 1), (LIT, 1), (",", 1), (LIT, 1), (")", 1),
        (ID, 2), ("=", 2), (STR, 2), ("+", 2), (STR, 2),
    ]  # fmt: skip
    assert result.parse_ok


def test_python_blocks_are_marked() -> None:
    nested = values("if a:\n    x = 1\n    y = 2\n", PY)
    dedented = values("if a:\n    x = 1\ny = 2\n", PY)

    assert nested == ["if", ID, ":", INDENT, ID, "=", LIT, ID, "=", LIT, DEDENT]
    assert nested != dedented


def test_python_keeps_keywords_and_builtin_constants() -> None:
    assert values("def f():\n    return None or True\n", PY) == [
        "def", ID, "(", ")", ":", INDENT, "return", "None", "or", "True", DEDENT,
    ]  # fmt: skip


def test_cpp_abstracts_identifiers_literals_and_comments() -> None:
    source = (
        "#include <vector>\n// note\nstd::vector<int> v; /* x */ char c = 'a'; v.push_back(0x1F);"
    )

    assert values(source, CPP) == [
        "#include", STR,
        ID, "::", ID, "<", "int", ">", ID, ";",
        "char", ID, "=", STR, ";",
        ID, ".", ID, "(", LIT, ")", ";",
    ]  # fmt: skip


def test_line_numbers_are_kept() -> None:
    tokens = normalize("int main()\n{\n\n  return 0;\n}\n", CPP).tokens

    assert [(t.value, t.line) for t in tokens] == [
        ("int", 1), (ID, 1), ("(", 1), (")", 1), ("{", 2),
        ("return", 4), (LIT, 4), (";", 4), ("}", 5),
    ]  # fmt: skip


def test_renaming_and_reformatting_do_not_change_the_stream() -> None:
    assert values(REFORMATTED_CPP, CPP) == values(ORIGINAL_CPP, CPP)
    assert values(RENAMED_CPP, CPP) == values(ORIGINAL_CPP, CPP)
    assert values(REFORMATTED_PY, PY) == values(ORIGINAL_PY, PY)


def test_python_semicolons_are_like_newlines() -> None:
    assert values("x = 1; y = 2\nif a: b()\n", PY) == values("x = 1\ny = 2\nif a:\n    b()\n", PY)


def test_parse_errors_are_recorded_and_tokens_still_produced() -> None:
    result = normalize("int main() { int x = 1 return x; }", CPP)

    assert not result.parse_ok
    assert result.parse_errors == ("line 1: missing ';'",)
    assert "return" in [t.value for t in result.tokens]

    broken = normalize("def f(:\n    x = = 2\n", PY)
    assert not broken.parse_ok
    assert all(message.startswith("line ") for message in broken.parse_errors)
    assert ID in [t.value for t in broken.tokens]


def test_error_report_is_capped() -> None:
    result = normalize("int x = 1\n" * 50, CPP, max_errors=3)

    assert len(result.parse_errors) == 4
    assert result.parse_errors[-1].startswith("... and ")


def test_deep_nesting_does_not_overflow() -> None:
    source = "x = " + "[" * 5000 + "]" * 5000 + "\n"

    assert len(normalize(source, PY).tokens) == 10_002


def test_empty_source() -> None:
    assert normalize("", PY).tokens == ()
