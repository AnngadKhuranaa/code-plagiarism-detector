"""Chunking, canonical text, pooling and similarity (no model needed)."""

import numpy as np
import pytest

from detection.embeddings import (
    Chunk,
    EmbeddedText,
    chunk_source,
    embed_score,
    embed_submission,
    pool,
)
from detection.normalize import SourceLanguage, parse_source
from detection.starter import starter_chunk_texts
from tests.fakes import FakeEmbedder
from tests.samples import (
    ORIGINAL_CPP,
    ORIGINAL_PY,
    REFORMATTED_CPP,
    REFORMATTED_PY,
    STARTER_PY,
    STARTER_STUDENT_A,
)

PY, CPP = SourceLanguage.PYTHON, SourceLanguage.CPP


def chunks(
    source: str,
    language: SourceLanguage = PY,
    min_tokens: int = 8,
    canonical: bool = True,
    exclude: frozenset[str] = frozenset(),
) -> list[Chunk]:
    tree = parse_source(source, language)
    return chunk_source(tree, source, language, min_tokens, canonical, exclude)


def first_line(chunk: Chunk) -> str:
    return chunk.text.split("\n")[0]


def test_python_chunks_are_functions_plus_top_level_code() -> None:
    result = chunks(ORIGINAL_PY, canonical=False)

    assert [first_line(c) for c in result] == [
        "import sys",  # top-level code, starting at line 1
        "def read_scores ( path ) :",
        "def average ( values ) :",
        "def grade ( avg ) :",
        "def main ( ) :",
    ]
    assert (result[1].start_line, result[1].end_line) == (4, 10)
    assert "def " not in result[0].text  # functions are not repeated in the remainder
    assert result[0].text == 'import sys\nif __name__ == "" :\n    main ( )'


def test_cpp_chunks() -> None:
    result = chunks(ORIGINAL_CPP, CPP, canonical=False)

    assert [first_line(c) for c in result] == [
        "#include <iostream>",
        "int partition ( vector < int > & a , int low , int high ) {",
        "void quickSort ( vector < int > & a , int low , int high ) {",
        "int main ( ) {",
    ]


@pytest.mark.parametrize(
    ("original", "reformatted", "language"),
    [(ORIGINAL_PY, REFORMATTED_PY, PY), (ORIGINAL_CPP, REFORMATTED_CPP, CPP)],
)
def test_layout_does_not_change_the_text(
    original: str, reformatted: str, language: SourceLanguage
) -> None:
    # Brace style, wrapped lines, one-line bodies, ";" and spacing all disappear.
    assert [c.text for c in chunks(original, language)] == [
        c.text for c in chunks(reformatted, language)
    ]


def test_python_indentation_is_relevelled() -> None:
    two_spaces = "def f(x):\n  if x:\n    return 1\n  return 2\n"
    four_spaces = "def f(x):\n    if x: return 1\n    return 2\n"

    assert [c.text for c in chunks(two_spaces, min_tokens=1)] == [
        c.text for c in chunks(four_spaces, min_tokens=1)
    ]
    assert chunks(two_spaces, min_tokens=1)[0].text == (
        "def v1 ( v2 ) :\n    if v2 :\n        return 1\n    return 2"
    )


def test_nested_functions_methods_and_decorators() -> None:
    source = (
        "class Box:\n"
        "    @property\n"
        "    def area(self):\n"
        "        def helper(x):\n"
        "            return x * x * 3.14159\n"
        "        return helper(self.side) + self.margin\n"
    )

    result = chunks(source, canonical=False)

    # "class Box:" alone is 3 tokens, below the minimum, so only the method is a chunk.
    assert [c.text for c in result] == [
        "@ property\n"
        "def area ( self ) :\n"
        "    def helper ( x ) :\n"  # the nested function stays with its parent
        "        return x * x * 3.14159\n"
        "    return helper ( self . side ) + self . margin"
    ]


def test_small_chunks_fall_back_to_the_whole_file() -> None:
    source = "def f():\n    return 1\nx = f()\n"

    assert chunks(source) == [Chunk("def v1 ( ) :\n    return 1\nv2 = v1 ( )", 1, 3, 12)]
    assert chunks("# only a comment\n") == []


def test_comments_and_strings_are_removed() -> None:
    a = 'def f(a):\n    # explain\n    return a  +  "hello"   # trailing\n'
    b = 'def f(a):\n    return a + "different text"\n'

    assert [c.text for c in chunks(a, min_tokens=1)] == [c.text for c in chunks(b, min_tokens=1)]
    assert chunks(b, min_tokens=1, canonical=False)[0].text == 'def f ( a ) :\n    return a + ""'


def test_canonical_names_hide_renaming_but_keep_meaningful_names() -> None:
    original = (
        "from collections import Counter\n"
        "def count_words(text, limit):\n"
        "    counts = Counter(text.split())\n"
        "    return sorted(counts.items(), key=len)[:limit]\n"
    )
    renamed = (
        original.replace("count_words", "tally")
        .replace("text", "s")
        .replace("limit", "n")
        .replace("counts", "c")
    )

    [_, first] = chunks(original, min_tokens=1)  # the import line comes first
    assert chunks(renamed, min_tokens=1)[1] == first
    # Builtins, attributes, keyword arguments and imported names stay as written.
    assert first.text == (
        "def v1 ( v2 , v3 ) :\n"
        "    v4 = Counter ( v2 . split ( ) )\n"
        "    return sorted ( v4 . items ( ) , key = len ) [ : v3 ]"
    )


def test_cpp_canonical_names_keep_library_and_members() -> None:
    source = "int total(std::vector<int>& xs) {\n    int s = 0;\n    sort(xs.begin(), xs.end());\n"
    source += "    for (int x : xs) s += x;\n    return s;\n}\n"

    assert chunks(source, CPP, min_tokens=1)[0].text == (
        "int v1 ( std :: vector < int > & v2 ) {\n"
        "    int v3 = 0 ;\n"
        "    sort ( v2 . begin ( ) , v2 . end ( ) ) ;\n"
        "    for ( int v4 : v2 ) v3 += v4 ;\n"
        "    return v3 ;\n"
        "}"
    )


def test_starter_code_is_excluded_item_by_item() -> None:
    template = starter_chunk_texts(STARTER_PY, PY)

    kept = chunks(STARTER_STUDENT_A, exclude=template)

    # read_matrix, print_matrix and the top-level code are template; solve() is not.
    assert len(chunks(STARTER_STUDENT_A)) == 4
    assert len(kept) == 1
    assert "range (" in kept[0].text  # the student's own rotation loop
    assert starter_chunk_texts(None, PY) == frozenset()


def test_an_added_prototype_does_not_bring_the_template_back() -> None:
    starter = (
        "#include <iostream>\nusing namespace std;\nstruct P { int x; int y; };\n"
        "int area(P p);\nint main() { P p{2, 3}; cout << area(p); return 0; }\n"
    )
    own = "int area(P p) {\n    return p.x * p.y;\n}\n"
    student = starter.replace("int area(P p);\n", "int area(P p);\nint helper(int v);\n")
    student = student.replace("#include <iostream>\n", "#include <iostream>\n#include <vector>\n")
    student += own + "int helper(int v) {\n    return v * 2 + 1;\n}\n"

    template = starter_chunk_texts(starter, CPP)
    texts = [c.text for c in chunks(student, CPP, min_tokens=1, exclude=template)]

    # Only the student's own lines remain: the extra include and prototype, and the
    # two bodies (P and area are names the code chose, so they are canonical too).
    assert texts == [
        "#include <vector>\nint v1 ( int v2 ) ;",
        "int v1 ( v2 v3 ) {\n    return v3 . x * v3 . y ;\n}",
        "int v1 ( int v2 ) {\n    return v2 * 2 + 1 ;\n}",
    ]


def test_pool_is_a_weighted_unit_mean() -> None:
    x, y = np.eye(3)[0] * 5, np.eye(3)[1]

    pooled = pool([EmbeddedText(x, 3.0), EmbeddedText(y, 1.0)])

    assert pooled is not None
    assert np.allclose(pooled, np.array([3, 1, 0]) / np.sqrt(10))
    assert pool([]) is None
    assert pool([EmbeddedText(np.zeros(3), 1.0), EmbeddedText(x, 0.0)]) is None


def test_embed_submission() -> None:
    embedder = FakeEmbedder()

    vector = embed_submission(chunks(ORIGINAL_PY), embedder)

    assert vector is not None and vector.shape == (768,)
    assert np.isclose(np.linalg.norm(vector), 1.0)
    assert embedder.calls == [5]  # every chunk of a submission in one call
    assert embed_submission([], embedder) is None


def test_embed_submission_rejects_a_short_answer() -> None:
    class Broken(FakeEmbedder):
        def embed(self, texts: object) -> list[EmbeddedText]:
            return []

    with pytest.raises(ValueError):
        embed_submission(chunks(ORIGINAL_PY), Broken())


def test_embed_score() -> None:
    a, b = np.array([1.0, 0.0]), np.array([0.0, 2.0])

    assert embed_score(a, a * 3) == pytest.approx(1.0)
    assert embed_score(a, b) == 0.0
    assert embed_score(a, -a) == 0.0  # clamped: opposite is no evidence
    assert embed_score(a, np.zeros(2)) == 0.0
