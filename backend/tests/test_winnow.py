import random

import pytest

from detection.normalize import Token
from detection.scoring import winnow_score
from detection.winnow import MODULUS, kgram_hashes, select_positions, token_hash, winnow


def tokens(values: list[str], line: int = 1) -> list[Token]:
    return [Token(v, line + i) for i, v in enumerate(values)]


def test_token_hash_is_stable() -> None:
    # Stored fingerprints depend on this exact value; changing the hash
    # function requires re-processing every batch.
    assert token_hash("ID") == 1668235096156738738
    assert 0 <= token_hash("anything") < MODULUS


def test_rolling_hash_equals_direct_hash() -> None:
    stream = tokens([random.Random(1).choice("abcdef") for _ in range(50)])
    k = 5

    def direct(i: int) -> int:
        h = 0
        for t in stream[i : i + k]:
            h = (h * 1_000_003 + token_hash(t.value)) % MODULUS
        return h

    assert kgram_hashes(stream, k) == [direct(i) for i in range(len(stream) - k + 1)]


def test_kgram_hash_depends_only_on_content() -> None:
    a = kgram_hashes(tokens(["x", "a", "b", "c"]), 3)
    b = kgram_hashes(tokens(["a", "b", "c", "y"], line=40), 3)

    assert a[1] == b[0]
    assert a[0] != a[1]


@pytest.mark.parametrize("seed", range(200))
def test_every_window_is_represented(seed: int) -> None:
    rng = random.Random(seed)
    w = rng.randint(1, 10)
    hashes = [rng.randint(0, 5) for _ in range(rng.randint(1, 60))]  # many ties

    selected = select_positions(hashes, w)

    assert selected == sorted(set(selected))
    for start in range(max(1, len(hashes) - w + 1)):
        window = hashes[start : start + w]
        assert any(start <= p < start + w and hashes[p] == min(window) for p in selected)


@pytest.mark.parametrize("seed", range(300))
def test_winnowing_guarantee(seed: int) -> None:
    """Any shared run of at least w + k - 1 tokens yields a common fingerprint."""
    rng = random.Random(seed)
    k, w = rng.randint(1, 15), rng.randint(1, 10)
    alphabet = [f"t{i}" for i in range(rng.randint(2, 8))]

    def noise() -> list[str]:
        return [rng.choice(alphabet) for _ in range(rng.randint(0, 40))]

    shared = [rng.choice(alphabet) for _ in range(w + k - 1)]
    a = winnow(tokens(noise() + shared + noise()), k, w)
    b = winnow(tokens(noise() + shared + noise()), k, w)

    assert {fp.hash for fp in a} & {fp.hash for fp in b}


def test_density_is_about_two_over_w_plus_one() -> None:
    rng = random.Random(7)
    k, w = 12, 8
    stream = tokens([f"t{rng.randint(0, 50)}" for _ in range(20_000)])

    density = len(winnow(stream, k, w)) / (len(stream) - k + 1)

    assert density == pytest.approx(2 / (w + 1), rel=0.1)


def test_fingerprint_line_range_covers_the_kgram() -> None:
    stream = [Token(v, line) for v, line in [("a", 1), ("b", 1), ("c", 2), ("d", 5), ("e", 6)]]

    fingerprints = winnow(stream, 3, 1)

    assert [(fp.position, fp.start_line, fp.end_line) for fp in fingerprints] == [
        (0, 1, 2),
        (1, 1, 5),
        (2, 2, 6),
    ]


def test_short_inputs() -> None:
    assert winnow(tokens(["a", "b"]), 3, 4) == []
    assert len(winnow(tokens(["a", "b", "c", "d"]), 3, 4)) == 1  # fewer k-grams than w
    with pytest.raises(ValueError):
        winnow(tokens(["a"]), 0, 4)


def test_winnow_score() -> None:
    assert winnow_score(5, 10, 20) == 0.5
    assert winnow_score(10, 10, 200) == 1.0
    assert winnow_score(0, 0, 10) == 0.0
    with pytest.raises(ValueError):
        winnow_score(-1, 1, 1)
