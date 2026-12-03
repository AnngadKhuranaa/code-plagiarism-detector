"""Pipeline stage 4 (SPEC 7.4): k-gram hashing and winnowing (Schleimer et al., 2003).

Every run of k consecutive tokens (a k-gram) gets a rolling hash. From every window
of w consecutive k-gram hashes the minimum is kept as a fingerprint. Because each
window contributes its minimum, any token run of at least w + k - 1 tokens shared by
two documents (which contains one whole window) yields a fingerprint in both.

Hashes must be identical in every process and on every run, since they are stored
and compared in the database, so Python's randomised ``hash()`` is never used.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

from detection.normalize import Token

MODULUS = (1 << 61) - 1  # Mersenne prime: hashes fit a signed 64-bit column
BASE = 1_000_003


@dataclass(frozen=True, slots=True)
class Fingerprint:
    hash: int
    position: int  # index of the k-gram's first token
    start_line: int
    end_line: int


@lru_cache(maxsize=4096)
def token_hash(value: str) -> int:
    """A stable 61-bit hash of one normalised token."""
    digest = hashlib.blake2b(value.encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big") % MODULUS


def kgram_hashes(tokens: Sequence[Token], k: int) -> list[int]:
    """Rabin-Karp rolling hash of every k-gram: one O(1) update per token."""
    if k < 1:
        raise ValueError("k must be at least 1")
    if len(tokens) < k:
        return []
    values = [token_hash(t.value) for t in tokens]
    top = pow(BASE, k - 1, MODULUS)  # weight of the token leaving the window
    h = 0
    for v in values[:k]:
        h = (h * BASE + v) % MODULUS
    hashes = [h]
    for i in range(k, len(values)):
        h = ((h - values[i - k] * top) * BASE + values[i]) % MODULUS
        hashes.append(h)
    return hashes


def select_positions(hashes: Sequence[int], w: int) -> list[int]:
    """Robust winnowing: the positions of the hashes chosen as fingerprints.

    Each window of w hashes selects its minimum. On a tie it keeps the previous
    selection if that is still in the window, otherwise it takes the rightmost
    minimum, which avoids extra fingerprints in repetitive code. Input shorter than
    one window is treated as a single window.
    """
    if w < 1:
        raise ValueError("w must be at least 1")
    if not hashes:
        return []
    selected: list[int] = []
    previous = -1
    for start in range(max(1, len(hashes) - w + 1)):
        window = range(start, min(start + w, len(hashes)))
        lowest = min(hashes[i] for i in window)
        if previous >= start and hashes[previous] == lowest:
            continue  # the same fingerprint still represents this window
        previous = max(i for i in window if hashes[i] == lowest)
        selected.append(previous)
    return selected


def winnow(tokens: Sequence[Token], k: int, w: int) -> list[Fingerprint]:
    """Fingerprints of one file, each with the line range of its k-gram."""
    hashes = kgram_hashes(tokens, k)
    return [
        Fingerprint(hashes[p], p, tokens[p].line, tokens[p + k - 1].line)
        for p in select_positions(hashes, w)
    ]
