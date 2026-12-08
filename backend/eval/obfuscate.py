"""Synthetic plagiarism (SPEC 8): labelled variants of a solution at levels L1 to L6.

Levels are cumulative, as in the Faidhi and Robinson hierarchy: a level-k variant
has every transformation of levels 1 to k.

* L1 comments, blank lines, spacing and brace style
* L2 consistent renaming of names the student chose
* L3 functions reordered (with prototypes in C++) and independent statements swapped
* L4 dead code: unused variables, never-taken branches, an unused helper
* L5 loop and conditional forms swapped (for/while, if/else, ternaries, +=)
* L6 partial rewrite: about half the assignment's functions replaced by another
  student's independent version of the same function

Every edit is made on the tree-sitter syntax tree, and only where it is safe:
names that the starter code fixes (``keep``), library names, attributes and keyword
arguments are never renamed; statements are swapped only when they share no
variables and call nothing; a for loop becomes a while loop only when that cannot
change its meaning. A transformation whose output no longer parses is dropped.
"""

import builtins
import keyword
import random
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from tree_sitter import Node

from detection.embeddings import _CPP_LIBRARY
from detection.normalize import COMMENTS, SourceLanguage, parse_source

LEVELS = ("L1", "L2", "L3", "L4", "L5", "L6")
PY, CPP = SourceLanguage.PYTHON, SourceLanguage.CPP

_STATEMENT_CONTAINERS = {PY: {"block", "module"}, CPP: {"compound_statement", "translation_unit"}}
_STRINGS = {
    PY: {"string", "concatenated_string"},
    CPP: {"string_literal", "raw_string_literal", "char_literal", "concatenated_string"},
}
_CALLS = {PY: {"call"}, CPP: {"call_expression", "new_expression", "delete_expression"}}
_SIMPLE_STATEMENTS = {PY: {"expression_statement"}, CPP: {"expression_statement", "declaration"}}
_SYMBOLIC_OPERATORS = frozenset(
    [
        "+",
        "-",
        "*",
        "/",
        "%",
        "//",
        "**",
        "==",
        "!=",
        "<",
        ">",
        "<=",
        ">=",
        "=",
        "+=",
        "-=",
        "*=",
        "/=",
        "%=",
        "&&",
        "||",
        "<<",
        ">>",
        "&",
        "|",
        "^",
    ]
)
_PY_KEYWORDS = frozenset(keyword.kwlist) | frozenset(keyword.softkwlist)
_CPP_KEYWORDS = frozenset(
    [
        "alignas",
        "alignof",
        "and",
        "and_eq",
        "asm",
        "auto",
        "bitand",
        "bitor",
        "bool",
        "break",
        "case",
        "catch",
        "char",
        "class",
        "compl",
        "const",
        "constexpr",
        "const_cast",
        "continue",
        "decltype",
        "default",
        "delete",
        "do",
        "double",
        "dynamic_cast",
        "else",
        "enum",
        "explicit",
        "export",
        "extern",
        "false",
        "float",
        "for",
        "friend",
        "goto",
        "if",
        "inline",
        "int",
        "long",
        "mutable",
        "namespace",
        "new",
        "noexcept",
        "not",
        "not_eq",
        "nullptr",
        "operator",
        "or",
        "or_eq",
        "private",
        "protected",
        "public",
        "register",
        "reinterpret_cast",
        "return",
        "short",
        "signed",
        "sizeof",
        "static",
        "static_assert",
        "static_cast",
        "struct",
        "switch",
        "template",
        "this",
        "throw",
        "true",
        "try",
        "typedef",
        "typeid",
        "typename",
        "union",
        "unsigned",
        "using",
        "virtual",
        "void",
        "volatile",
        "wchar_t",
        "while",
        "xor",
        "xor_eq",
    ]
)
_RESERVED = {
    PY: _PY_KEYWORDS | frozenset(dir(builtins)) | {"self", "cls"},
    CPP: _CPP_KEYWORDS | _CPP_LIBRARY,
}
_STUDENT_COMMENTS = (
    "check the input",
    "main loop",
    "update the running totals",
    "edge case",
    "TODO: tidy this up",
    "store the result",
    "go through every item",
    "this part was tricky",
    "compute the answer",
    "helper step",
)
_NAME_WORDS = [
    "value",
    "item",
    "node",
    "total",
    "count",
    "temp",
    "result",
    "entry",
    "data",
    "index",
    "current",
    "acc",
    "buffer",
    "store",
    "holder",
    "element",
    "record",
    "info",
    "amount",
    "flag",
    "pos",
    "cursor",
    "marker",
    "bucket",
    "score",
    "limit",
    "key",
    "slot",
    "tally",
    "sum_of",
    "probe",
    "target",
]


@dataclass(frozen=True)
class _Edit:
    start: int
    end: int
    text: str


def _apply(source: str, edits: list[_Edit]) -> str:
    data = source.encode()
    ordered = sorted(edits, key=lambda e: (e.start, e.end))
    for first, second in zip(ordered, ordered[1:], strict=False):
        if first.end > second.start:
            raise ValueError("overlapping edits")
    for edit in reversed(ordered):
        data = data[: edit.start] + edit.text.encode() + data[edit.end :]
    return data.decode()


def _walk(node: Node, skip: set[str] | None = None) -> Iterator[Node]:
    """Pre-order, without descending into node types in ``skip``."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        if skip is None or current.type not in skip:
            stack.extend(reversed(current.children))


def _text(node: Node, data: bytes) -> str:
    return data[node.start_byte : node.end_byte].decode()


def _line_start(data: bytes, offset: int) -> int:
    return data.rfind(b"\n", 0, offset) + 1


def _indent(data: bytes, node: Node) -> str | None:
    """Leading whitespace of the node's line, or None if the line starts with other code."""
    prefix = data[_line_start(data, node.start_byte) : node.start_byte]
    return prefix.decode() if not prefix.strip() else None


def _line_indent(data: bytes, node: Node) -> str:
    start = _line_start(data, node.start_byte)
    line = data[start : node.start_byte].decode()
    return line[: len(line) - len(line.lstrip())]


def parses(source: str, language: SourceLanguage) -> bool:
    return not parse_source(source, language).root_node.has_error


def _statements(container: Node) -> list[Node]:
    return [c for c in container.named_children if c.type not in COMMENTS]


def _code_walk(node: Node, language: SourceLanguage) -> Iterator[Node]:
    """Nodes that are code. Python f-string holes are code, so strings are entered there;
    tree-sitter puts identifiers inside a Python string only in its interpolations."""
    return _walk(node, None if language is PY else _STRINGS[language])


def _identifiers(node: Node, language: SourceLanguage) -> set[str]:
    kinds = {"identifier", "field_identifier"}
    return {
        n.text.decode()
        for n in _code_walk(node, language)
        if n.type in kinds and n.text is not None
    }


def _contains(node: Node, kinds: set[str]) -> bool:
    return any(n.type in kinds for n in _walk(node))


# --- L1: comments, blank lines, spacing, braces ---------------------------------------


def add_noise(source: str, language: SourceLanguage, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, language).root_node
    marker = "#" if language is PY else "//"
    edits: list[_Edit] = []
    for node in _walk(root, _STRINGS[language]):
        parent = node.parent
        if parent is None or parent.type not in _STATEMENT_CONTAINERS[language]:
            continue
        if not node.is_named or node.type in COMMENTS:
            continue
        indent = _indent(data, node)
        if indent is None:
            continue
        start = _line_start(data, node.start_byte)
        roll = rng.random()
        if roll < 0.35:
            edits.append(_Edit(start, start, f"{indent}{marker} {rng.choice(_STUDENT_COMMENTS)}\n"))
        elif roll < 0.5:
            edits.append(_Edit(start, start, "\n"))

    if rng.random() < 0.6:  # this student likes spaces around operators and after commas
        edits.extend(_spacing_edits(root, data, language))
    if language is CPP and rng.random() < 0.5:  # and/or braces on their own line
        edits.extend(_allman_edits(root, data))
    return _apply(source, edits)


def _gap(data: bytes, start: int, end: int, text: str) -> _Edit | None:
    if start > end or b"\n" in data[start:end] or data[start:end] == text.encode():
        return None
    return _Edit(start, end, text)


def _spacing_edits(root: Node, data: bytes, language: SourceLanguage) -> list[_Edit]:
    operator_parents = {
        PY: {"binary_operator", "comparison_operator", "augmented_assignment", "assignment"},
        CPP: {"binary_expression", "assignment_expression"},
    }[language]
    edits: list[_Edit] = []
    for node in _walk(root, _STRINGS[language]):
        before, after = node.prev_sibling, node.next_sibling
        if before is None or after is None or node.is_named:
            continue
        parent = node.parent
        if parent is not None and parent.type in operator_parents:
            if node.type in _SYMBOLIC_OPERATORS:
                edits += [
                    e
                    for e in (
                        _gap(data, before.end_byte, node.start_byte, " "),
                        _gap(data, node.end_byte, after.start_byte, " "),
                    )
                    if e
                ]
        elif node.type == "," and after.type not in (")", "]", "}"):
            edits += [
                e
                for e in (
                    _gap(data, before.end_byte, node.start_byte, ""),
                    _gap(data, node.end_byte, after.start_byte, " "),
                )
                if e
            ]
    return edits


def _allman_edits(root: Node, data: bytes) -> list[_Edit]:
    owners = {"function_definition", "if_statement", "for_statement", "while_statement"}
    edits = []
    for node in _walk(root, _STRINGS[CPP]):
        parent, before = node.parent, node.prev_sibling
        if node.type != "compound_statement" or parent is None or before is None:
            continue
        if parent.type in owners:
            edit = _gap(data, before.end_byte, node.start_byte, "\n" + _line_indent(data, parent))
            if edit:
                edits.append(edit)
    return edits


# --- L2: renaming ------------------------------------------------------------------------


def _py_scope(node: Node) -> Node | None:
    current = node.parent
    while current is not None:
        if current.type in ("function_definition", "lambda", "class_definition", "module"):
            return current
        current = current.parent
    return None


def _py_binding(node: Node) -> bool:
    """Is this identifier where Python binds a name (definition, parameter, target)?"""
    parent = node.parent
    if parent is None:
        return False
    if parent.type in ("function_definition", "class_definition"):
        if parent.child_by_field_name("name") != node:
            return False
        scope = _py_scope(parent)
        return scope is not None and scope.type != "class_definition"  # methods are attributes
    scope = _py_scope(node)
    if scope is None or scope.type == "class_definition":  # class attributes
        return False
    current = node
    while (holder := current.parent) is not None and holder.type in (
        "default_parameter",
        "typed_parameter",
        "typed_default_parameter",
        "list_splat_pattern",
        "dictionary_splat_pattern",
    ):
        if (
            holder.type in ("default_parameter", "typed_default_parameter")
            and holder.child_by_field_name("name") != current
        ):
            return False  # a name used in a default value, not the parameter itself
        current = holder
    if current.parent is not None and current.parent.type in ("parameters", "lambda_parameters"):
        return True
    current = node
    while (container := current.parent) is not None and container.type in (
        "pattern_list",
        "tuple_pattern",
        "list_pattern",
        "tuple",
        "list",
        "parenthesized_expression",
        "list_splat_pattern",
    ):
        current = container
    holder = current.parent
    if holder is None:
        return False
    if holder.type in ("assignment", "augmented_assignment", "for_statement", "for_in_clause"):
        return holder.child_by_field_name("left") == current
    if holder.type == "named_expression":
        return holder.child_by_field_name("name") == current
    return holder.type == "as_pattern_target"


_CPP_DECLARATORS = {
    "pointer_declarator",
    "reference_declarator",
    "array_declarator",
    "init_declarator",
    "function_declarator",
    "parenthesized_declarator",
}
_CPP_DECLARATION_ROOTS = {
    "declaration",
    "parameter_declaration",
    "optional_parameter_declaration",
    "function_definition",
    "for_range_loop",
}


def _cpp_binding(node: Node) -> bool:
    """Is this identifier the name declared by a declaration (variable, parameter, function)?"""
    current = node
    while True:
        parent = current.parent
        if parent is None or parent.child_by_field_name("declarator") != current:
            return False
        if parent.type in _CPP_DECLARATION_ROOTS:
            return True
        if parent.type not in _CPP_DECLARATORS:
            return False
        current = parent


def _is_member_name(node: Node) -> bool:
    """Python attribute names and keyword-argument names: part of someone else's API."""
    parent = node.parent
    if parent is None:
        return False
    if parent.type == "attribute":
        return parent.child_by_field_name("attribute") == node
    if parent.type == "keyword_argument":
        return parent.child_by_field_name("name") == node
    return False


def _python_imports(root: Node) -> set[str]:
    names: set[str] = set()
    for node in _walk(root):
        if node.type in ("import_statement", "import_from_statement"):
            names |= {n.text.decode() for n in _walk(node) if n.type == "identifier" and n.text}
    return names


def bound_names(source: str, language: SourceLanguage, top_level_only: bool = False) -> set[str]:
    """Names the code itself binds (functions, parameters, variables)."""
    root = parse_source(source, language).root_node
    is_binding = _py_binding if language is PY else _cpp_binding
    names = set()
    for node in _code_walk(root, language):
        if node.type != "identifier" or node.text is None or not is_binding(node):
            continue
        if top_level_only:
            if language is PY:
                definition = node.parent
                scope = _py_scope(
                    definition
                    if definition is not None and definition.type.endswith("_definition")
                    else node
                )
                if scope is None or scope.type != "module":
                    continue
            elif any(a.type in ("compound_statement", "parameter_list") for a in _ancestors(node)):
                continue
        names.add(node.text.decode())
    if language is PY:
        names |= _python_imports(root) if top_level_only else set()
    return names


def _ancestors(node: Node) -> Iterator[Node]:
    current = node.parent
    while current is not None:
        yield current
        current = current.parent


def interface_names(starter: str | None, language: SourceLanguage) -> frozenset[str]:
    """Top-level names the starter code defines: renaming them would break the assignment."""
    if not starter:
        return frozenset()
    return frozenset(bound_names(starter, language, top_level_only=True))


def _fresh_name(rng: random.Random, taken: set[str], language: SourceLanguage) -> str:
    while True:
        word = rng.choice(_NAME_WORDS)
        prefix = rng.choice(("", "my", "the", "tmp", "new", "cur"))
        if language is PY:
            name = f"{prefix}_{word}" if prefix else word
        else:
            name = prefix + word.title().replace("_", "") if prefix else word.replace("_", "")
        if rng.random() < 0.3:
            name += str(rng.randint(1, 9))
        if name not in taken and name not in _RESERVED[language]:
            taken.add(name)
            return name


def rename_identifiers(
    source: str, language: SourceLanguage, rng: random.Random, keep: frozenset[str] = frozenset()
) -> str:
    root = parse_source(source, language).root_node
    candidates = bound_names(source, language) - keep - _RESERVED[language] - {"main"}
    candidates = {n for n in candidates if not (n.startswith("__") and n.endswith("__"))}
    if language is PY:
        keyword_args = {
            n.text.decode()
            for n in _walk(root)
            if n.type == "identifier" and n.text and _is_member_name(n)
        }
        candidates -= keyword_args | _python_imports(root)
    taken = {
        n.text.decode()
        for n in _walk(root)
        if n.text and n.type.endswith("identifier") and n.child_count == 0
    }
    mapping = {name: _fresh_name(rng, taken, language) for name in sorted(candidates)}
    edits = [
        _Edit(n.start_byte, n.end_byte, mapping[n.text.decode()])
        for n in _code_walk(root, language)
        if n.type == "identifier"
        and n.text is not None
        and n.text.decode() in mapping
        and not _is_member_name(n)
    ]
    return _apply(source, edits)


# --- L3: reordering ----------------------------------------------------------------------


def reorder(source: str, language: SourceLanguage, rng: random.Random) -> str:
    source = _shuffle_functions(source, language, rng)
    return _swap_statements(source, language, rng)


def _function_slots(root: Node, language: SourceLanguage) -> list[Node]:
    kinds = (
        {"function_definition", "decorated_definition"}
        if language is PY
        else {"function_definition"}
    )
    return [c for c in root.named_children if c.type in kinds]


def _shuffle_functions(source: str, language: SourceLanguage, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, language).root_node
    slots = _function_slots(root, language)
    if len(slots) < 2:
        return source
    if language is PY:
        # Module-level code that runs before the last function must not call anything.
        before_last = [c for c in root.named_children if c.end_byte < slots[-1].start_byte]
        if any(c not in slots and _contains(c, _CALLS[PY]) for c in before_last):
            return source
    else:
        for slot in slots:
            header = data[slot.start_byte : _body(slot).start_byte].decode()
            if "auto" in header.split() or _contains(slot, {"optional_parameter_declaration"}):
                return source  # prototypes would be invalid or redefine defaults
    texts = [_text(s, data) for s in slots]
    order = list(range(len(slots)))
    for _ in range(10):
        rng.shuffle(order)
        if order != sorted(order):
            break
    new_texts = [texts[i] for i in order]
    if language is CPP:
        # Declare every function first, so calls still compile in the new order.
        prototypes = [
            data[s.start_byte : _body(s).start_byte].decode().strip() + ";"
            for s in slots
            if _function_name(s, data) != "main"
        ]
        new_texts[0] = "\n".join(prototypes) + "\n\n" + new_texts[0]
    edits = [_Edit(s.start_byte, s.end_byte, t) for s, t in zip(slots, new_texts, strict=True)]
    return _apply(source, edits)


def _body(function: Node) -> Node:
    body = function.child_by_field_name("body")
    if body is None:
        raise ValueError("function without a body")
    return body


def _function_name(function: Node, data: bytes) -> str | None:
    if function.type == "decorated_definition":
        inner = function.child_by_field_name("definition")
        return _function_name(inner, data) if inner is not None else None
    name = function.child_by_field_name("name")
    if name is not None:
        return _text(name, data)
    declarator = function.child_by_field_name("declarator")
    while declarator is not None and declarator.type != "function_declarator":
        declarator = declarator.child_by_field_name("declarator")
    if declarator is None:
        return None
    inner = declarator.child_by_field_name("declarator")
    return _text(inner, data) if inner is not None and inner.type == "identifier" else None


def _independent(a: Node, b: Node, language: SourceLanguage) -> bool:
    for node in (a, b):
        if node.type not in _SIMPLE_STATEMENTS[language] or _contains(node, _CALLS[language]):
            return False
        if language is PY:
            inner = node.named_children[0] if node.named_child_count == 1 else None
            if inner is None or inner.type not in ("assignment", "augmented_assignment"):
                return False  # only plain assignments; never docstrings or bare expressions
    names_a, names_b = _identifiers(a, language), _identifiers(b, language)
    return bool(names_a) and bool(names_b) and not names_a & names_b


def _swap_statements(source: str, language: SourceLanguage, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, language).root_node
    edits: list[_Edit] = []
    for container in _walk(root, _STRINGS[language]):
        if container.type not in _STATEMENT_CONTAINERS[language]:
            continue
        statements = _statements(container)
        i = 0
        while i + 1 < len(statements):
            a, b = statements[i], statements[i + 1]
            if (
                _indent(data, a) is not None
                and _indent(data, a) == _indent(data, b)
                and _independent(a, b, language)
                and rng.random() < 0.7
            ):
                edits += [
                    _Edit(a.start_byte, a.end_byte, _text(b, data)),
                    _Edit(b.start_byte, b.end_byte, _text(a, data)),
                ]
                i += 2
            else:
                i += 1
    return _apply(source, edits)


# --- L4: dead code -----------------------------------------------------------------------


def insert_dead_code(source: str, language: SourceLanguage, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, language).root_node
    taken = _identifiers(root, language)
    edits: list[_Edit] = []
    for function in _walk(root, _STRINGS[language]):
        if function.type != "function_definition":
            continue
        body = function.child_by_field_name("body")
        if body is None:
            continue
        places = [s for s in _statements(body) if _indent(data, s) is not None]
        if language is CPP and body.parent is not None and body.parent.type == "switch_statement":
            continue
        for statement in rng.sample(places, k=min(len(places), rng.randint(1, 2))):
            indent = _indent(data, statement) or ""
            start = _line_start(data, statement.start_byte)
            dead = _dead_statement(language, rng, taken, indent)
            edits.append(_Edit(start, start, dead))
    slots = _function_slots(root, language)
    if slots:
        start = _line_start(data, slots[0].start_byte)
        edits.append(_Edit(start, start, _dead_function(language, rng, taken)))
    return _apply(source, edits)


def _dead_statement(
    language: SourceLanguage, rng: random.Random, taken: set[str], indent: str
) -> str:
    name, number = _fresh_name(rng, taken, language), rng.randint(0, 9)
    if language is PY:
        options = [
            f"{name} = {number}",
            f"{name} = [{number}, {number + 1}]",
            f"if False:\n{indent}    {name} = {number}",
            f"for _ in range(0):\n{indent}    pass",
        ]
    else:
        options = [
            f"int {name} = {number};",
            f"bool {name} = false;",
            f"if (false) {{\n{indent}    int {name} = {number};\n{indent}}}",
            f"for (int {name} = 0; {name} < 0; {name}++) {{\n{indent}}}",
        ]
    return f"{indent}{rng.choice(options)}\n"


def _dead_function(language: SourceLanguage, rng: random.Random, taken: set[str]) -> str:
    name, param = _fresh_name(rng, taken, language), _fresh_name(rng, taken, language)
    if language is PY:
        return f"def {name}({param}):\n    return [{param}] * 2\n\n\n"
    return f"static int {name}(int {param}) {{\n    return {param} * 2;\n}}\n\n"


# --- L5: loop and conditional forms --------------------------------------------------------


def swap_forms(source: str, language: SourceLanguage, rng: random.Random) -> str:
    passes = _PY_FORMS if language is PY else _CPP_FORMS
    for transform in passes:
        changed = transform(source, rng)
        if parses(changed, language):
            source = changed
    return source


def _outermost(nodes: list[Node]) -> list[Node]:
    """Drop nodes nested inside another chosen node, so edits never overlap."""
    chosen: list[Node] = []
    for node in sorted(nodes, key=lambda n: (n.start_byte, -n.end_byte)):
        if not any(c.start_byte <= node.start_byte and node.end_byte <= c.end_byte for c in chosen):
            chosen.append(node)
    return chosen


def _written(node: Node, data: bytes) -> set[str]:
    """Names a Python subtree may change: assignment targets and objects of method calls."""
    names = set()
    for n in _walk(node):
        if n.type in ("assignment", "augmented_assignment", "for_statement", "for_in_clause"):
            left = n.child_by_field_name("left")
            if left is not None:
                names |= {_text(i, data) for i in _walk(left) if i.type == "identifier"}
        if n.type == "call":
            function = n.child_by_field_name("function")
            if function is not None and function.type == "attribute":
                obj = function.child_by_field_name("object")
                if obj is not None:
                    names |= {_text(i, data) for i in _walk(obj) if i.type == "identifier"}
    return names


def _py_for_to_while(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, PY).root_node
    chosen = []
    for loop in _walk(root, _STRINGS[PY]):
        if loop.type != "for_statement" or rng.random() < 0.3:
            continue
        target, iterable = loop.child_by_field_name("left"), loop.child_by_field_name("right")
        body = loop.child_by_field_name("body")
        indent = _indent(data, loop)
        if None in (target, iterable, body, indent) or loop.child_by_field_name("alternative"):
            continue
        assert target is not None and iterable is not None and body is not None
        if target.type != "identifier" or iterable.type != "call":
            continue
        function, arguments = (
            iterable.child_by_field_name("function"),
            iterable.child_by_field_name("arguments"),
        )
        if function is None or arguments is None or _text(function, data) != "range":
            continue
        args = arguments.named_children
        if not 1 <= len(args) <= 2 or any(a.type == "keyword_argument" for a in args):
            continue
        if _contains(body, {"continue_statement"}) or _indent(data, body) is None:
            continue
        name = _text(target, data)
        stop = args[-1]
        if name in _written(body, data) or _identifiers(stop, PY) & _written(body, data):
            continue
        if _contains(stop, {"call"}) and not re.fullmatch(r"len\(\w+\)", _text(stop, data)):
            continue
        scope = _py_scope(loop)
        if scope is None:
            continue
        uses = [
            n
            for n in _walk(scope)
            if n.type == "identifier" and n.text is not None and n.text.decode() == name
        ]
        if any(not (loop.start_byte <= n.start_byte < loop.end_byte) for n in uses):
            continue  # the loop variable is used outside the loop
        chosen.append((loop, name, args, body, indent or ""))
    edits = []
    for loop, name, args, body, indent in chosen:
        start = _text(args[0], data) if len(args) == 2 else "0"
        body_indent = _indent(data, body) or indent + "    "
        body_text = data[_line_start(data, body.start_byte) : body.end_byte].decode()
        text = (
            f"{name} = {start}\n{indent}while {name} < {_text(args[-1], data)}:\n"
            f"{body_text}\n{body_indent}{name} += 1"
        )
        edits.append(_Edit(loop.start_byte, loop.end_byte, text))
    return _apply(source, _edits_outermost(edits))


def _edits_outermost(edits: list[_Edit]) -> list[_Edit]:
    kept: list[_Edit] = []
    for edit in sorted(edits, key=lambda e: (e.start, -e.end)):
        if not any(k.start <= edit.start and edit.end <= k.end for k in kept) and not any(
            edit.start < k.end and k.start < edit.end for k in kept
        ):
            kept.append(edit)
    return kept


def _py_swap_if_else(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, PY).root_node
    edits: list[_Edit] = []
    for node in _walk(root, _STRINGS[PY]):
        if node.type != "if_statement" or rng.random() < 0.4:
            continue
        alternatives = [c for c in node.children if c.type in ("elif_clause", "else_clause")]
        condition = node.child_by_field_name("condition")
        consequence = node.child_by_field_name("consequence")
        if len(alternatives) != 1 or alternatives[0].type != "else_clause" or condition is None:
            continue
        other = alternatives[0].child_by_field_name("body")
        if consequence is None or other is None:
            continue
        if _indent(data, consequence) is None or _indent(data, consequence) != _indent(data, other):
            continue
        a_start, b_start = (
            _line_start(data, consequence.start_byte),
            _line_start(data, other.start_byte),
        )
        edits += [
            _Edit(condition.start_byte, condition.end_byte, f"not ({_text(condition, data)})"),
            _Edit(a_start, consequence.end_byte, data[b_start : other.end_byte].decode()),
            _Edit(b_start, other.end_byte, data[a_start : consequence.end_byte].decode()),
        ]
    return _apply(source, _group_outermost(edits, 3))


def _group_outermost(edits: list[_Edit], size: int) -> list[_Edit]:
    """Keep whole groups of ``size`` edits that overlap no edit of an earlier group."""
    kept: list[_Edit] = []
    for i in range(0, len(edits), size):
        group = edits[i : i + size]
        if all(not (e.start < k.end and k.start < e.end) for e in group for k in kept):
            kept += group
    return kept


def _py_conditional_expression(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, PY).root_node
    edits = []
    for node in _outermost(
        [n for n in _walk(root, _STRINGS[PY]) if n.type == "conditional_expression"]
    ):
        parts = node.named_children
        if len(parts) != 3 or rng.random() < 0.3:
            continue
        value, condition, other = (_text(p, data) for p in parts)
        edits.append(
            _Edit(node.start_byte, node.end_byte, f"{other} if not ({condition}) else {value}")
        )
    return _apply(source, edits)


def _py_augmented(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, PY).root_node
    edits = []
    for node in _walk(root, _STRINGS[PY]):
        if node.type != "augmented_assignment" or rng.random() < 0.3:
            continue
        left, right = node.child_by_field_name("left"), node.child_by_field_name("right")
        operator = node.child_by_field_name("operator")
        if left is None or right is None or operator is None or left.type != "identifier":
            continue
        op = _text(operator, data)[:-1]
        if op not in ("+", "-", "*"):
            continue
        name = _text(left, data)
        edits.append(
            _Edit(node.start_byte, node.end_byte, f"{name} = {name} {op} ({_text(right, data)})")
        )
    return _apply(source, _edits_outermost(edits))


def _cpp_for_to_while(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, CPP).root_node
    edits = []
    for loop in _outermost([n for n in _walk(root, _STRINGS[CPP]) if n.type == "for_statement"]):
        if rng.random() < 0.3 or _indent(data, loop) is None:
            continue
        body = loop.child_by_field_name("body")
        if body is None or _contains(body, {"continue_statement"}):
            continue
        init = loop.child_by_field_name("initializer")
        condition = loop.child_by_field_name("condition")
        update = loop.child_by_field_name("update")
        indent = _indent(data, loop) or ""
        init_text = _text(init, data) if init is not None else ""
        if init_text and not init_text.endswith(";"):
            init_text += ";"
        inner = (
            data[body.start_byte + 1 : body.end_byte - 1].decode().strip("\n")
            if body.type == "compound_statement"
            else indent + "    " + _text(body, data)
        )
        lines = [
            "{",
            f"{indent}    {init_text}" if init_text else None,
            f"{indent}    while ({_text(condition, data) if condition is not None else 'true'}) {{",
            inner,
            f"{indent}        {_text(update, data)};" if update is not None else None,
            f"{indent}    }}",
            f"{indent}}}",
        ]
        edits.append(
            _Edit(loop.start_byte, loop.end_byte, "\n".join(x for x in lines if x is not None))
        )
    return _apply(source, edits)


def _cpp_while_to_for(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, CPP).root_node
    edits = []
    for loop in _walk(root, _STRINGS[CPP]):
        if loop.type != "while_statement" or rng.random() < 0.4:
            continue
        condition = loop.child_by_field_name("condition")
        if condition is None or condition.named_child_count != 1:
            continue
        inner = _text(condition.named_children[0], data)
        edits.append(_Edit(loop.start_byte, condition.end_byte, f"for (; {inner}; )"))
    return _apply(source, _edits_outermost(edits))


def _cpp_swap_if_else(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, CPP).root_node
    edits: list[_Edit] = []
    for node in _walk(root, _STRINGS[CPP]):
        if node.type != "if_statement" or rng.random() < 0.4:
            continue
        condition = node.child_by_field_name("condition")
        consequence = node.child_by_field_name("consequence")
        alternative = node.child_by_field_name("alternative")
        if condition is None or consequence is None or alternative is None:
            continue
        other = alternative.named_children[-1] if alternative.named_children else None
        if (
            other is None
            or consequence.type != "compound_statement"
            or other.type != "compound_statement"
        ):
            continue
        value = condition.child_by_field_name("value")
        if value is None or condition.child_by_field_name("initializer") is not None:
            continue
        edits += [
            _Edit(value.start_byte, value.end_byte, f"!({_text(value, data)})"),
            _Edit(consequence.start_byte, consequence.end_byte, _text(other, data)),
            _Edit(other.start_byte, other.end_byte, _text(consequence, data)),
        ]
    return _apply(source, _group_outermost(edits, 3))


def _cpp_ternary(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, CPP).root_node
    edits = []
    for node in _outermost(
        [n for n in _walk(root, _STRINGS[CPP]) if n.type == "conditional_expression"]
    ):
        condition = node.child_by_field_name("condition")
        consequence = node.child_by_field_name("consequence")
        alternative = node.child_by_field_name("alternative")
        if condition is None or consequence is None or alternative is None or rng.random() < 0.3:
            continue
        test, then, other = (_text(n, data) for n in (condition, consequence, alternative))
        edits.append(_Edit(node.start_byte, node.end_byte, f"!({test}) ? {other} : {then}"))
    return _apply(source, edits)


def _cpp_increments(source: str, rng: random.Random) -> str:
    data = source.encode()
    root = parse_source(source, CPP).root_node
    edits = []
    for node in _walk(root, _STRINGS[CPP]):
        parent = node.parent
        if node.type != "update_expression" or parent is None or rng.random() < 0.3:
            continue
        argument = node.child_by_field_name("argument")
        operator = node.child_by_field_name("operator")
        if argument is None or operator is None or argument.type != "identifier":
            continue
        name, op = _text(argument, data), _text(operator, data)[0]
        if parent.type == "expression_statement":
            edits.append(_Edit(node.start_byte, node.end_byte, f"{name} {op}= 1"))
        elif parent.type == "for_statement" and parent.child_by_field_name("update") == node:
            edits.append(_Edit(node.start_byte, node.end_byte, f"{op}{op}{name}"))
    return _apply(source, edits)


_PY_FORMS: tuple[Callable[[str, random.Random], str], ...] = (
    _py_for_to_while,
    _py_swap_if_else,
    _py_conditional_expression,
    _py_augmented,
)
_CPP_FORMS: tuple[Callable[[str, random.Random], str], ...] = (
    _cpp_increments,
    _cpp_for_to_while,
    _cpp_while_to_for,
    _cpp_swap_if_else,
    _cpp_ternary,
)


# --- L6: partial rewrite -----------------------------------------------------------------


def _top_level_definitions(root: Node, data: bytes, language: SourceLanguage) -> dict[str, Node]:
    """Top-level names defined in a file (functions, classes, globals) and their nodes."""
    found: dict[str, Node] = {}
    for child in root.named_children:
        if child.type in ("function_definition", "decorated_definition"):
            name = _function_name(child, data)
            if name:
                found[name] = child
        elif language is PY and child.type == "class_definition":
            name_node = child.child_by_field_name("name")
            if name_node is not None:
                found[_text(name_node, data)] = child
        elif language is PY and child.type == "expression_statement":
            for n in _walk(child):
                if n.type == "identifier" and _py_binding(n):
                    found[_text(n, data)] = child
        elif language is CPP and child.type == "declaration":
            for n in _walk(child):
                if n.type == "identifier" and _cpp_binding(n):
                    found.setdefault(_text(n, data), child)
    return found


def _imports(root: Node, data: bytes, language: SourceLanguage) -> list[tuple[str, set[str]]]:
    """Import statements (or #include lines) with the names they bind."""
    result = []
    for child in root.named_children:
        if language is PY and child.type in ("import_statement", "import_from_statement"):
            bound = set()
            for n in _walk(child):
                if n.type == "aliased_import":
                    alias = n.child_by_field_name("alias")
                    if alias is not None:
                        bound.add(_text(alias, data))
                elif (
                    n.type == "dotted_name"
                    and n.parent is not None
                    and n.parent.type != "aliased_import"
                    # "from x import y" binds y, not the module x
                    and n != child.child_by_field_name("module_name")
                ):
                    bound.add(_text(n, data).split(".")[0])
            result.append((_text(child, data), bound))
        elif language is CPP and child.type in ("preproc_include", "using_declaration"):
            result.append((_text(child, data).strip(), set()))
    return result


def partial_rewrite(
    source: str,
    language: SourceLanguage,
    rng: random.Random,
    donor: str,
    keep: frozenset[str],
) -> str:
    """Replace about half of the interface functions with the donor's versions.

    The donor's helpers, constants and imports that a borrowed function needs come
    with it. A function is not borrowed if one of those would clash with a
    different definition of the same name in this file.
    """
    data, donor_data = source.encode(), donor.encode()
    root = parse_source(source, language).root_node
    donor_root = parse_source(donor, language).root_node
    mine = _top_level_definitions(root, data, language)
    theirs = _top_level_definitions(donor_root, donor_data, language)
    shared = sorted(
        name
        for name in keep & mine.keys() & theirs.keys()
        if name != "main"
        and mine[name].type in ("function_definition", "decorated_definition")
        and _text(mine[name], data) != _text(theirs[name], donor_data)
    )
    if not shared:
        return source
    rng.shuffle(shared)
    borrowed: dict[str, str] = {}
    extra: dict[str, str] = {}
    for name in shared[: max(1, (len(shared) + 1) // 2)]:
        needed = _dependencies(theirs[name], theirs, donor_data, language) - {name}
        clash = any(
            dep in mine and _text(mine[dep], data) != _text(theirs[dep], donor_data)
            for dep in needed
        )
        if clash:
            continue
        borrowed[name] = _text(theirs[name], donor_data)
        for dep in needed:
            if dep not in mine and dep not in keep:
                extra[dep] = _text(theirs[dep], donor_data)
    if not borrowed:
        return source

    edits = [
        _Edit(mine[name].start_byte, mine[name].end_byte, text) for name, text in borrowed.items()
    ]
    slots = _function_slots(root, language)
    if extra and slots:
        start = _line_start(data, slots[0].start_byte)
        block = "\n\n\n" if language is PY else "\n\n"
        unique = list(dict.fromkeys(extra.values()))
        edits.append(_Edit(start, start, block.join(unique) + block))
    used = " ".join(borrowed.values()) + " " + " ".join(extra.values())
    have = {line for line, _ in _imports(root, data, language)}
    new_imports = [
        line
        for line, bound in _imports(donor_root, donor_data, language)
        if line not in have
        and (language is CPP or any(re.search(rf"\b{re.escape(b)}\b", used) for b in bound))
    ]
    if new_imports:
        import_kinds = {
            PY: ("import_statement", "import_from_statement"),
            CPP: ("preproc_include",),
        }[language]
        last = [c for c in root.named_children if c.type in import_kinds]
        position = 0
        if last:
            line_end = data.find(b"\n", last[-1].end_byte - 1)
            position = len(data) if line_end == -1 else line_end + 1
        edits.append(_Edit(position, position, "\n".join(new_imports) + "\n"))
    return _apply(source, edits)


def _dependencies(
    node: Node, definitions: dict[str, Node], data: bytes, language: SourceLanguage
) -> set[str]:
    """Top-level names ``node`` refers to, followed transitively."""
    kinds = {"identifier", "type_identifier"}
    needed: set[str] = set()
    pending = [node]
    while pending:
        current = pending.pop()
        for n in _walk(current, _STRINGS[language]):
            if n.type in kinds and n.text is not None:
                name = n.text.decode()
                if name in definitions and name not in needed and definitions[name] is not node:
                    needed.add(name)
                    pending.append(definitions[name])
    return needed


# --- levels --------------------------------------------------------------------------------


def obfuscate(
    source: str,
    language: SourceLanguage,
    level: str,
    seed: int,
    keep: frozenset[str] = frozenset(),
    donor: str | None = None,
) -> str:
    """A variant at ``level`` (cumulative). ``keep``: names the assignment fixes.

    L6 needs ``donor``, another independent solution of the same assignment.
    """
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}")
    depth = LEVELS.index(level) + 1
    rng = random.Random(f"{seed}:{level}")
    steps: list[Callable[[str], str]] = []
    if depth >= 6:
        if donor is None:
            raise ValueError("L6 needs a donor solution")
        steps.append(lambda s: partial_rewrite(s, language, rng, donor, keep))
    if depth >= 3:
        steps.append(lambda s: reorder(s, language, rng))
    if depth >= 5:
        steps.append(lambda s: swap_forms(s, language, rng))
    if depth >= 4:
        steps.append(lambda s: insert_dead_code(s, language, rng))
    if depth >= 2:
        steps.append(lambda s: rename_identifiers(s, language, rng, keep))
    steps.append(lambda s: add_noise(s, language, rng))
    for step in steps:
        changed = step(source)
        if parses(changed, language) or not parses(source, language):
            source = changed
    return source
