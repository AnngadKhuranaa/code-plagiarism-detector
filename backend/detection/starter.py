"""Pipeline stage 3 (SPEC 7.3): starter-code exclusion, for fingerprints and AST profiles.

Every k-gram of the instructor's starter code is excluded, not just the starter's own
fingerprints. Winnowing picks a window's minimum, so a student whose code surrounds
the template differently can select a k-gram from inside the template that the
starter's own winnowing passed over; only the full set catches all of them.
"""

from collections.abc import Iterable

from detection.ast_profile import build_profile
from detection.embeddings import template_texts
from detection.normalize import SourceLanguage, normalize, parse_source
from detection.winnow import Fingerprint, kgram_hashes


def starter_hashes(starter_code: str | None, language: SourceLanguage, k: int) -> frozenset[int]:
    """Hashes of every k-gram in the starter code (empty if there is none)."""
    if not starter_code or not starter_code.strip():
        return frozenset()
    return frozenset(kgram_hashes(normalize(starter_code, language).tokens, k))


def exclude_starter(
    fingerprints: Iterable[Fingerprint], excluded: frozenset[int]
) -> list[Fingerprint]:
    return [fp for fp in fingerprints if fp.hash not in excluded]


def starter_subtree_hashes(
    starter_code: str | None, language: SourceLanguage, min_nodes: int
) -> frozenset[int]:
    """Structural hashes of every subtree in the starter code that a profile would keep.

    Subtree hashes do not depend on surrounding code, so the starter's own profile
    is exactly the set that template code contributes to a student's profile.
    """
    if not starter_code or not starter_code.strip():
        return frozenset()
    tree = parse_source(starter_code, language)
    return frozenset(build_profile([("starter", tree)], language, min_nodes).occurrences)


def starter_chunk_texts(
    starter_code: str | None, language: SourceLanguage, canonical_names: bool = True
) -> frozenset[str]:
    """Template functions and top-level items, to leave out of embeddings.

    Template code that every student keeps would otherwise pull all submissions
    towards each other in embedding space. Pass the result to
    ``chunk_source(exclude=...)``.
    """
    if not starter_code or not starter_code.strip():
        return frozenset()
    return template_texts(
        parse_source(starter_code, language), starter_code, language, canonical_names
    )
