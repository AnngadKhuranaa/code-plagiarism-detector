"""Pipeline stage 2 (SPEC 7.2): parse with tree-sitter and normalise to a token stream.

Renaming and reformatting must not change the stream, so identifiers become ``ID``,
literals become ``LIT`` or ``STR``, and comments and whitespace disappear. Keywords,
operators and punctuation are kept as written: they carry the program's structure.
Python has no braces, so its blocks are marked with synthetic ``INDENT``/``DEDENT``
tokens; otherwise ``if a: x`` followed by ``y`` would equal ``if a: x; y`` nested.

Parsing never fails: tree-sitter recovers from syntax errors, and the errors are
reported alongside whatever tokens could be read.
"""

from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache

import tree_sitter_cpp
import tree_sitter_python
from tree_sitter import Language, Node, Parser, Tree


class SourceLanguage(StrEnum):
    CPP = "CPP"
    PYTHON = "PYTHON"


ID = "ID"
LIT = "LIT"
STR = "STR"
INDENT = "INDENT"
DEDENT = "DEDENT"

COMMENTS = frozenset({"comment"})

# Tokens that only separate statements, like the newlines that are already dropped.
_SEPARATORS: dict[SourceLanguage, frozenset[str]] = {
    SourceLanguage.PYTHON: frozenset({";"}),
    SourceLanguage.CPP: frozenset(),
}

_IDENTIFIERS: dict[SourceLanguage, frozenset[str]] = {
    SourceLanguage.PYTHON: frozenset({"identifier"}),
    SourceLanguage.CPP: frozenset(
        {
            "identifier",
            "field_identifier",
            "type_identifier",  # user-defined types can be renamed too
            "namespace_identifier",
            "statement_identifier",
        }
    ),
}

_LITERALS: dict[SourceLanguage, frozenset[str]] = {
    SourceLanguage.PYTHON: frozenset({"integer", "float"}),
    SourceLanguage.CPP: frozenset({"number_literal", "preproc_arg"}),
}

# Matched as one token, without looking inside (f-string holes, escapes, ...).
_STRINGS: dict[SourceLanguage, frozenset[str]] = {
    SourceLanguage.PYTHON: frozenset({"string", "concatenated_string"}),
    SourceLanguage.CPP: frozenset(
        {
            "string_literal",
            "raw_string_literal",
            "concatenated_string",
            "char_literal",
            "system_lib_string",
            "user_defined_literal",
        }
    ),
}

_BLOCKS: dict[SourceLanguage, frozenset[str]] = {
    SourceLanguage.PYTHON: frozenset({"block"}),
    SourceLanguage.CPP: frozenset(),  # braces are real tokens
}


@dataclass(frozen=True, slots=True)
class Token:
    value: str
    line: int  # 1-based line where the token starts


@dataclass(frozen=True)
class NormalizedSource:
    tokens: tuple[Token, ...]
    parse_errors: tuple[str, ...]  # "line N: ..." messages, at most the given limit

    @property
    def parse_ok(self) -> bool:
        return not self.parse_errors


@lru_cache
def _language(language: SourceLanguage) -> Language:
    if language is SourceLanguage.PYTHON:
        return Language(tree_sitter_python.language())
    return Language(tree_sitter_cpp.language())


def _line(node: Node) -> int:
    return node.start_point.row + 1


def abstract_class(node_type: str, language: SourceLanguage) -> str | None:
    """``ID``, ``LIT`` or ``STR`` for nodes whose spelling must be ignored, else None."""
    if node_type in _IDENTIFIERS[language]:
        return ID
    if node_type in _LITERALS[language]:
        return LIT
    if node_type in _STRINGS[language]:
        return STR
    return None


def parse_source(source: str, language: SourceLanguage) -> Tree:
    """Parse once; the tree feeds both the token stream and the AST profile."""
    return Parser(_language(language)).parse(source.encode("utf-8", "surrogatepass"))


def normalize(source: str, language: SourceLanguage, max_errors: int = 20) -> NormalizedSource:
    """Token stream of ``source`` with identifiers and literals abstracted."""
    return normalize_tree(parse_source(source, language), language, max_errors)


def normalize_tree(tree: Tree, language: SourceLanguage, max_errors: int = 20) -> NormalizedSource:
    """Token stream of an already parsed tree."""
    identifiers, literals = _IDENTIFIERS[language], _LITERALS[language]
    strings, blocks = _STRINGS[language], _BLOCKS[language]
    separators = _SEPARATORS[language]
    tokens: list[Token] = []
    errors: list[str] = []
    error_count = 0

    def report(message: str) -> None:
        nonlocal error_count
        error_count += 1
        if len(errors) < max_errors:
            errors.append(message)

    def enter(node: Node) -> bool:
        """Emit tokens for ``node``; return whether to descend into its children."""
        kind = node.type
        if node.is_missing:  # inserted by error recovery; not in the source
            report(f"line {_line(node)}: missing {kind!r}")
            return False
        if node.is_error:
            report(f"line {_line(node)}: syntax error")
            return True
        if kind in COMMENTS:
            return False
        if kind in strings:
            tokens.append(Token(STR, _line(node)))
            return False
        if kind in blocks:
            tokens.append(Token(INDENT, _line(node)))
            return True
        if node.child_count:
            return True
        if kind in identifiers:
            tokens.append(Token(ID, _line(node)))
        elif kind in literals:
            tokens.append(Token(LIT, _line(node)))
        elif kind in separators:
            pass
        elif not node.is_named:
            tokens.append(Token(kind, _line(node)))  # keyword, operator or punctuation
        elif node.text:  # other named leaves: int, auto, True, None, this, ...
            tokens.append(Token(node.text.decode("utf-8", "replace"), _line(node)))
        return False

    def leave(node: Node) -> None:
        if node.type in blocks and not node.is_missing:
            tokens.append(Token(DEDENT, node.end_point.row + 1))

    # Iterative walk: deeply nested hostile input cannot exhaust the Python stack.
    cursor = tree.walk()
    done = False
    while not done:
        if enter(cursor.node) and cursor.goto_first_child():  # type: ignore[arg-type]
            continue
        while True:
            leave(cursor.node)  # type: ignore[arg-type]
            if cursor.goto_next_sibling():
                break
            if not cursor.goto_parent():
                done = True
                break

    if error_count > len(errors):
        errors.append(f"... and {error_count - len(errors)} more")
    return NormalizedSource(tuple(tokens), tuple(errors))
