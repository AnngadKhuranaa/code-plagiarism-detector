"""Pipeline stage 6 (SPEC 7.6): chunking, pooling and similarity for code embeddings.

"Normalised" here means the text a code model should see: comments removed, string
contents blanked, and a canonical layout (tokens single-spaced; line breaks and
indentation derived from the code, not the student's formatting). With canonical names on,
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


def _token_text(
    leaf: Node,
    source: bytes,
    language: SourceLanguage,
    keep: frozenset[str] | None,
    names: dict[str, str],
) -> str:
    kind = abstract_class(leaf.type, language)
    text = source[leaf.start_byte : leaf.end_byte].decode("utf-8", "replace")
    if kind == STR and leaf.type not in _UNBLANKED_STRINGS:
        return '""'
    if kind == ID and keep is not None and not _is_given_name(leaf, text, language, keep):
        return names.setdefault(text, f"v{len(names) + 1}")
    return text


_OPENERS, _CLOSERS = frozenset("([{"), frozenset(")]}")


def _starts(leaf: Node, kinds: tuple[str, ...], parent_kinds: tuple[str, ...] = ()) -> bool:
    """Does an enclosing node of one of ``kinds`` (or a child of ``parent_kinds``) begin here?"""
    for ancestor in _ancestors(leaf):
        if ancestor.start_byte != leaf.start_byte:
            return False
        parent = ancestor.parent
        if ancestor.type in kinds or (parent is not None and parent.type in parent_kinds):
            return True
    return False


def _render_python(leaves: Sequence[Node], texts: Sequence[str]) -> str:
    """One statement per line, tokens spaced, indentation re-levelled.

    Lines continued inside brackets are joined, one-line bodies ("if x: return y")
    move to their own indented line, ";" separators become line breaks, and each
    indentation step becomes four spaces whatever width the student used.
    """
    lines: list[tuple[int, list[str]]] = []
    columns: list[int] = []  # open indentation columns, innermost last
    depth = 0
    previous: Node | None = None
    for leaf, text in zip(leaves, texts, strict=True):
        if text == ";" and leaf.parent is not None and leaf.parent.type in ("block", "module"):
            continue  # a statement separator, like a newline
        column = leaf.start_point.column
        if previous is None or (leaf.start_point.row > previous.end_point.row and depth == 0):
            while columns and column < columns[-1]:
                columns.pop()
            if not columns or column > columns[-1]:
                columns.append(column)
            lines.append((len(columns) - 1, []))
        elif depth == 0 and _starts(leaf, ("block",)):
            columns.append(column)  # inline body: one level deeper
            lines.append((len(columns) - 1, []))
        elif depth == 0 and _starts(leaf, (), ("block", "module")):
            lines.append((len(columns) - 1, []))  # after ";": same level
        lines[-1][1].append(text)
        if text in _OPENERS:
            depth += 1
        elif text in _CLOSERS:
            depth = max(depth - 1, 0)
        previous = leaf
    return "\n".join("    " * level + " ".join(words) for level, words in lines)


def _render_cpp(leaves: Sequence[Node], texts: Sequence[str]) -> str:
    """Canonical layout, ignoring the student's line breaks and brace style."""
    lines: list[str] = []
    current: list[str] = []
    braces = parens = 0

    def end_line() -> None:
        nonlocal current
        if current:
            lines.append("    " * max(braces, 0) + " ".join(current))
            current = []

    for i, (leaf, text) in enumerate(zip(leaves, texts, strict=True)):
        if text == "}":
            end_line()
            braces -= 1
        current.append(text)
        following = texts[i + 1] if i + 1 < len(texts) else None
        if text in "([":
            parens += 1
        elif text in ")]":
            parens = max(parens - 1, 0)
        if text == "{":
            end_line()
            braces += 1
        elif (
            (text == ";" and parens == 0)
            or (text == "}" and following not in (";", ",", ")", "else", "while"))
            or _ends_directive(leaf, leaves[i + 1] if following is not None else None)
        ):
            end_line()
    end_line()
    return "\n".join(lines)


def _ends_directive(leaf: Node, following: Node | None) -> bool:
    """Is this the last token of a preprocessor line (#include, #define, ...)?"""
    directive = next((a for a in _ancestors(leaf) if a.type.startswith("preproc")), None)
    return directive is not None and (
        following is None or not directive.start_byte <= following.start_byte < directive.end_byte
    )


def _ancestors(node: Node) -> Iterator[Node]:
    current = node.parent
    while current is not None:
        yield current
        current = current.parent


def _render(
    leaves: Sequence[Node], source: bytes, language: SourceLanguage, keep: frozenset[str] | None
) -> str:
    """Rebuild canonical text from tokens; ``keep`` is None to leave every name as written.

    Layout is canonical (tokens single-spaced, line breaks and indentation derived from
    the code), so reformatting a copy cannot move its embedding.
    """
    names: dict[str, str] = {}
    texts = [_token_text(leaf, source, language, keep, names) for leaf in leaves]
    if language is SourceLanguage.PYTHON:
        return _render_python(leaves, texts)
    return _render_cpp(leaves, texts)


def _chunk(
    leaves: Sequence[Node],
    source: bytes,
    language: SourceLanguage,
    keep: frozenset[str] | None,
) -> Chunk:
    return Chunk(
        _render(leaves, source, language, keep),
        leaves[0].start_point.row + 1,
        leaves[-1].end_point.row + 1,
        len(leaves),
    )


def _split(tree: Tree, language: SourceLanguage) -> tuple[list[list[Node]], dict[int, list[Node]]]:
    """Leaves of each function, and all other leaves grouped by top-level item."""
    functions = _FUNCTIONS[language]
    function_leaves: list[list[Node]] = []
    items: dict[int, list[Node]] = {}
    for top in tree.root_node.children:
        stack = [top]
        while stack:
            node = stack.pop()
            if node.is_missing or node.type in COMMENTS:
                continue
            if node.type in functions:
                leaves = list(_leaves(node, language))
                if leaves:
                    function_leaves.append(leaves)
            elif _is_token(node, language):
                items.setdefault(top.start_byte, []).append(node)
            else:
                stack.extend(reversed(node.children))
    return function_leaves, items


def chunk_source(
    tree: Tree,
    source: str,
    language: SourceLanguage,
    min_tokens: int,
    canonical_names: bool = True,
    exclude: frozenset[str] = frozenset(),
) -> list[Chunk]:
    """Function chunks plus one chunk for everything outside functions, in source order.

    ``exclude`` holds ``template_texts`` of the starter code: functions and top-level
    items (an include, a struct, a prototype) identical to the template are left
    out one by one, so adding a prototype or an include does not bring the whole
    template back. Chunks with fewer than ``min_tokens`` tokens (one-line getters,
    a bare import) are dropped; if nothing is left, everything not excluded becomes
    a single chunk.
    """
    encoded = source.encode("utf-8", "surrogatepass")
    keep = _imported_names(tree, language) if canonical_names else None
    function_leaves, items = _split(tree, language)
    own_functions = [
        (leaves, chunk)
        for leaves in function_leaves
        if (chunk := _chunk(leaves, encoded, language, keep)).text not in exclude
    ]
    outside = [
        leaf
        for _, leaves in sorted(items.items())
        if _render(leaves, encoded, language, keep) not in exclude
        for leaf in leaves
    ]
    chunks = [chunk for _, chunk in own_functions]
    if outside:
        chunks.append(_chunk(outside, encoded, language, keep))

    kept = [c for c in chunks if c.tokens >= min_tokens]
    if kept:
        return sorted(kept, key=lambda c: (c.start_line, c.end_line))
    everything = sorted(
        [leaf for leaves, _ in own_functions for leaf in leaves] + outside,
        key=lambda n: n.start_byte,
    )
    return [_chunk(everything, encoded, language, keep)] if everything else []


def template_texts(
    tree: Tree, source: str, language: SourceLanguage, canonical_names: bool = True
) -> frozenset[str]:
    """Rendered functions and top-level items of starter code, for ``chunk_source(exclude=...)``."""
    encoded = source.encode("utf-8", "surrogatepass")
    keep = _imported_names(tree, language) if canonical_names else None
    function_leaves, items = _split(tree, language)
    return frozenset(
        _render(leaves, encoded, language, keep) for leaves in [*function_leaves, *items.values()]
    )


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
