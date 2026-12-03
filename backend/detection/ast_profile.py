"""Pipeline stage 5 (SPEC 7.5): AST profiles from structural subtree hashes.

Every subtree gets a hash of its shape alone: its node type and its children's
hashes, with identifiers, literals and strings reduced to ``ID``/``LIT``/``STR`` and
comments and punctuation dropped. Renaming variables therefore changes nothing, and
moving a function only changes the hashes of the nodes that contain it. Subtrees
smaller than a minimum size (``x = 1``) are too common to be evidence and are not
kept. A submission's profile is the multiset of the remaining hashes, each with the
line ranges where it occurs, so matches can be shown in the code.
"""

import hashlib
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from tree_sitter import Node, Tree

from detection.normalize import COMMENTS, STR, SourceLanguage, abstract_class

# Pure layout: the node types around them already say what they delimit.
_PUNCTUATION = frozenset({"(", ")", "[", "]", "{", "}", ",", ";", ":"})


@dataclass(frozen=True, slots=True)
class SubtreeOccurrence:
    file: str
    start_line: int
    end_line: int
    size: int  # nodes in the subtree, as counted for the hash


@dataclass
class SubtreeProfile:
    """Subtree hash -> every place it occurs. The multiset is the occurrence counts."""

    occurrences: dict[int, list[SubtreeOccurrence]] = field(default_factory=dict)

    def counts(self) -> Counter[int]:
        return Counter({h: len(places) for h, places in self.occurrences.items()})

    def to_json(self) -> tuple[dict[str, int], dict[str, list[list[Any]]]]:
        """(multiset, locations) for JSONB columns, whose keys must be strings."""
        counts = {str(h): len(places) for h, places in self.occurrences.items()}
        locations = {
            str(h): [[o.file, o.start_line, o.end_line, o.size] for o in places]
            for h, places in self.occurrences.items()
        }
        return counts, locations

    @classmethod
    def from_json(cls, locations: Mapping[str, list[list[Any]]]) -> "SubtreeProfile":
        return cls(
            {
                int(h): [SubtreeOccurrence(str(f), int(s), int(e), int(n)) for f, s, e, n in places]
                for h, places in locations.items()
            }
        )


@dataclass(frozen=True, slots=True)
class SubtreeMatch:
    file_a: str
    lines_a: tuple[int, int]
    file_b: str
    lines_b: tuple[int, int]
    size: int


def _digest(label: str, children: Iterable[int]) -> int:
    h = hashlib.blake2b(label.encode(), digest_size=8)
    for child in children:
        h.update(child.to_bytes(8, "big"))
    return int.from_bytes(h.digest(), "big") >> 1  # 63 bits: fits a signed BIGINT


def _end_line(node: Node) -> int:
    row, column = node.end_point.row, node.end_point.column
    # A node ending at column 0 stops at the end of the previous line.
    return row if column == 0 and row > node.start_point.row else row + 1


def _label(node: Node, language: SourceLanguage) -> str | None:
    """What the hash sees of a node, or None to leave the node out entirely."""
    if node.is_missing or node.type in COMMENTS:
        return None
    if not node.is_named and node.type in _PUNCTUATION:
        return None
    return abstract_class(node.type, language) or node.type


def _hash_tree(
    tree: Tree,
    file: str,
    language: SourceLanguage,
    min_nodes: int,
    profile: SubtreeProfile,
) -> None:
    """Post-order walk with an explicit stack, so deep nesting cannot overflow."""
    results: dict[int, tuple[int, int]] = {}  # node id -> (hash, size)
    stack: list[tuple[Node, bool]] = [(tree.root_node, False)]
    while stack:
        node, children_done = stack.pop()
        label = _label(node, language)
        if label is None:
            continue
        # Abstracted nodes (identifiers, literals, whole strings) are leaves.
        leaf = label == STR or node.child_count == 0 or label != node.type
        if not children_done and not leaf:
            stack.append((node, True))
            stack.extend((child, False) for child in reversed(node.children))
            continue
        child_results = (
            [] if leaf else [results.pop(c.id) for c in node.children if c.id in results]
        )
        value = _digest(label, (h for h, _ in child_results))
        size = 1 + sum(n for _, n in child_results)
        results[node.id] = (value, size)
        if size >= min_nodes:
            place = SubtreeOccurrence(file, node.start_point.row + 1, _end_line(node), size)
            profile.occurrences.setdefault(value, []).append(place)


def build_profile(
    files: Iterable[tuple[str, Tree]],
    language: SourceLanguage,
    min_nodes: int,
    excluded: frozenset[int] = frozenset(),
) -> SubtreeProfile:
    """Profile of one submission's parsed files, minus any ``excluded`` hashes."""
    if min_nodes < 1:
        raise ValueError("min_nodes must be at least 1")
    profile = SubtreeProfile()
    for path, tree in files:
        _hash_tree(tree, path, language, min_nodes, profile)
    for value in excluded & profile.occurrences.keys():
        del profile.occurrences[value]
    return profile


def _covered(kept: list[SubtreeOccurrence], place: SubtreeOccurrence) -> bool:
    return any(
        k.file == place.file and k.start_line <= place.start_line and place.end_line <= k.end_line
        for k in kept
    )


def matched_subtrees(a: SubtreeProfile, b: SubtreeProfile) -> list[SubtreeMatch]:
    """Line ranges of the largest subtrees the two submissions share.

    Occurrences of a shared hash are paired in source order. A match lying inside an
    already reported, larger match on both sides adds nothing and is dropped, so a
    copied function is reported once rather than once per statement.
    """

    def in_order(places: list[SubtreeOccurrence]) -> list[SubtreeOccurrence]:
        return sorted(places, key=lambda o: (o.file, o.start_line, o.end_line))

    candidates: list[tuple[SubtreeOccurrence, SubtreeOccurrence]] = []
    for value in a.occurrences.keys() & b.occurrences.keys():
        # Extra occurrences on one side have no partner and are not matches.
        pairs = zip(in_order(a.occurrences[value]), in_order(b.occurrences[value]), strict=False)
        candidates.extend(pairs)
    candidates.sort(key=lambda m: (-m[0].size, m[0].file, m[0].start_line, m[1].start_line))

    kept_a: list[SubtreeOccurrence] = []
    kept_b: list[SubtreeOccurrence] = []
    matches: list[SubtreeMatch] = []
    for in_a, in_b in candidates:
        if _covered(kept_a, in_a) and _covered(kept_b, in_b):
            continue
        kept_a.append(in_a)
        kept_b.append(in_b)
        matches.append(
            SubtreeMatch(
                in_a.file,
                (in_a.start_line, in_a.end_line),
                in_b.file,
                (in_b.start_line, in_b.end_line),
                in_a.size,
            )
        )
    matches.sort(key=lambda m: (m.file_a, m.lines_a, m.file_b, m.lines_b))
    return matches
