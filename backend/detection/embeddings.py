"""Pipeline stage 6 (SPEC 7.6): chunking, pooling and similarity for code embeddings.

"Normalised" here means the text a code model should see: comments removed, string
contents blanked, whitespace collapsed and indentation kept. With canonical names on,
names the student chose become ``v1, v2, ...`` in order of first use within the
chunk, while names that carry meaning the student did not choose (builtins,
attributes, keyword arguments, imports, the C++ standard library) stay. Measured on
the test samples, the model's cosine depends heavily on identifier names: a renamed
copy scored barely above unrelated code (0.64 vs 0.55) with real names and clearly
above it (0.99 vs 0.74) with canonical names.

Chunks are whole functions (the unit of meaning) plus the top-level code outside
them. The embedder splits any chunk longer than its window into fixed, overlapping
windows, which is also the fallback for long code that has no functions.
"""

import builtins
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import numpy.typing as npt
from tree_sitter import Node, Tree

from detection.normalize import COMMENTS, ID, STR, SourceLanguage, abstract_class

Vector = npt.NDArray[np.float64]

_FUNCTIONS: dict[SourceLanguage, frozenset[str]] = {
    # Outermost match wins, so a decorated function keeps its decorators.
    SourceLanguage.PYTHON: frozenset({"decorated_definition", "function_definition"}),
    SourceLanguage.CPP: frozenset({"function_definition"}),
}
# Kept as written: include paths and single characters are not prose.
_UNBLANKED_STRINGS = frozenset({"system_lib_string", "char_literal"})

_PYTHON_BUILTINS = frozenset(dir(builtins))
_PYTHON_IMPORTS = frozenset({"import_statement", "import_from_statement"})
# Common names reachable through "using namespace std;" or the C library.
_CPP_LIBRARY = frozenset(
    [
        "std",
        "cout",
        "cin",
        "cerr",
        "endl",
        "getline",
        "string",
        "vector",
        "map",
        "set",
        "unordered_map",
        "unordered_set",
        "multimap",
        "multiset",
        "pair",
        "tuple",
        "array",
        "deque",
        "list",
        "queue",
        "priority_queue",
        "stack",
        "bitset",
        "swap",
        "sort",
        "stable_sort",
        "reverse",
        "max",
        "min",
        "abs",
        "fill",
        "accumulate",
        "find",
        "count",
        "lower_bound",
        "upper_bound",
        "binary_search",
        "next_permutation",
        "make_pair",
        "make_tuple",
        "move",
        "size_t",
        "printf",
        "scanf",
        "puts",
        "strlen",
        "strcmp",
        "strcpy",
        "memset",
        "memcpy",
        "malloc",
        "free",
        "exit",
        "sqrt",
        "pow",
        "floor",
        "ceil",
        "INT_MAX",
        "INT_MIN",
        "LLONG_MAX",
        "LLONG_MIN",
        "main",
    ]
)


@dataclass(frozen=True)
class Chunk:
    text: str
    start_line: int
    end_line: int
    tokens: int  # source tokens, used to drop trivial chunks


@dataclass(frozen=True)
class EmbeddedText:
    vector: Vector
    weight: float  # how much this text counts when pooling (its model token count)


class Embedder(Protocol):
    @property
    def dim(self) -> int: ...

    def embed(self, texts: Sequence[str]) -> list[EmbeddedText]: ...


def _is_token(node: Node, language: SourceLanguage) -> bool:
    """A leaf of the rendered text: a real leaf, or a whole string literal."""
    return node.child_count == 0 or abstract_class(node.type, language) == STR


def _leaves(node: Node, language: SourceLanguage) -> Iterator[Node]:
    """Source tokens under ``node`` in order, without comments."""
    stack = [node]
    while stack:
        current = stack.pop()
        if current.is_missing or current.type in COMMENTS:
            continue
        if _is_token(current, language):
            yield current
        else:
            stack.extend(reversed(current.children))


def _imported_names(tree: Tree, language: SourceLanguage) -> frozenset[str]:
    """Every identifier spelled in a Python import statement (modules and their names)."""
    if language is not SourceLanguage.PYTHON:
        return frozenset()
    names: set[str] = set()
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type in _PYTHON_IMPORTS:
            names.update(
                leaf.text.decode("utf-8", "replace")
                for leaf in _leaves(node, language)
                if leaf.type == "identifier" and leaf.text
            )
        else:
            stack.extend(node.children)
    return frozenset(names)


def _is_given_name(leaf: Node, text: str, language: SourceLanguage, keep: frozenset[str]) -> bool:
    """True for names the student did not choose, which keep their meaning for the model."""
    if text in keep:
        return True
    parent = leaf.parent
    if language is SourceLanguage.CPP:
        return (
            leaf.type in ("field_identifier", "namespace_identifier")
            or text in _CPP_LIBRARY
            or (parent is not None and parent.type == "qualified_identifier")
        )
    if text in _PYTHON_BUILTINS:
        return True
    if parent is None:
        return False
    if parent.type == "attribute":
        return parent.child_by_field_name("attribute") == leaf
    if parent.type == "keyword_argument":
        return parent.child_by_field_name("name") == leaf
    return False


def _render(
    leaves: Sequence[Node],
    source: bytes,
    language: SourceLanguage,
    indent: int,
    keep: frozenset[str] | None,
) -> str:
    """Rebuild text from tokens; ``keep`` is None to leave every name as written."""
    parts: list[str] = []
    names: dict[str, str] = {}
    previous: Node | None = None
    for leaf in leaves:
        if previous is not None:
            if leaf.start_point.row > previous.end_point.row:
                parts.append("\n" + " " * max(0, leaf.start_point.column - indent))
            elif leaf.start_byte > previous.end_byte:
                parts.append(" ")
        kind = abstract_class(leaf.type, language)
        text = source[leaf.start_byte : leaf.end_byte].decode("utf-8", "replace")
        if kind == STR and leaf.type not in _UNBLANKED_STRINGS:
            text = '""'
        elif kind == ID and keep is not None and not _is_given_name(leaf, text, language, keep):
            text = names.setdefault(text, f"v{len(names) + 1}")
        parts.append(text)
        previous = leaf
    return "".join(parts)


def _chunk(
    leaves: Sequence[Node],
    source: bytes,
    language: SourceLanguage,
    indent: int,
    keep: frozenset[str] | None,
) -> Chunk:
    return Chunk(
        _render(leaves, source, language, indent, keep),
        leaves[0].start_point.row + 1,
        leaves[-1].end_point.row + 1,
        len(leaves),
    )


def chunk_source(
    tree: Tree,
    source: str,
    language: SourceLanguage,
    min_tokens: int,
    canonical_names: bool = True,
) -> list[Chunk]:
    """Function chunks plus one chunk for everything outside functions, in source order.

    Chunks with fewer than ``min_tokens`` tokens (one-line getters, a bare import)
    are dropped; if nothing is left, the whole file becomes a single chunk.
    """
    encoded = source.encode("utf-8", "surrogatepass")
    keep = _imported_names(tree, language) if canonical_names else None
    functions = _FUNCTIONS[language]
    chunks: list[Chunk] = []
    outside: list[Node] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.is_missing or node.type in COMMENTS:
            continue
        if node.type in functions:
            leaves = list(_leaves(node, language))
            if leaves:
                chunks.append(_chunk(leaves, encoded, language, node.start_point.column, keep))
        elif _is_token(node, language):
            outside.append(node)
        else:
            stack.extend(reversed(node.children))
    if outside:
        chunks.append(_chunk(outside, encoded, language, 0, keep))

    kept = [c for c in chunks if c.tokens >= min_tokens]
    if not kept:
        everything = list(_leaves(tree.root_node, language))
        return [_chunk(everything, encoded, language, 0, keep)] if everything else []
    return sorted(kept, key=lambda c: (c.start_line, c.end_line))


def pool(embedded: Sequence[EmbeddedText]) -> Vector | None:
    """Weighted mean of unit-length vectors, scaled back to unit length.

    Weighting by size stops a two-line helper from counting as much as the main
    algorithm. Returns None when there is nothing to pool.
    """
    usable = [e for e in embedded if e.weight > 0 and np.linalg.norm(e.vector) > 0]
    if not usable:
        return None
    matrix = np.stack([e.vector / np.linalg.norm(e.vector) for e in usable]).astype(np.float64)
    weights = np.array([e.weight for e in usable], dtype=np.float64)
    mean: Vector = (matrix * weights[:, None]).sum(axis=0) / weights.sum()
    norm = float(np.linalg.norm(mean))
    return mean / norm if norm > 0 else None


def embed_submission(chunks: Sequence[Chunk], embedder: Embedder) -> Vector | None:
    """One vector for a submission, or None if it has no code to embed."""
    if not chunks:
        return None
    embedded = embedder.embed([c.text for c in chunks])
    if len(embedded) != len(chunks):
        raise ValueError("embedder returned a different number of vectors than texts")
    return pool(embedded)


def embed_score(a: Vector, b: Vector) -> float:
    """Cosine similarity in [0, 1]; opposite directions are no evidence, not negative."""
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denominator == 0:
        return 0.0
    return min(max(float(np.dot(a, b)) / denominator, 0.0), 1.0)
