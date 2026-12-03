import math

import pytest

from detection.fusion import FusionParams, PairScores, contributions, fuse, is_flagged

MAX = FusionParams("weighted_max", weight_winnow=1.0, weight_ast=0.9, weight_embed=0.8)


def test_weighted_max_takes_the_strongest_weighted_evidence() -> None:
    assert fuse(PairScores(0.2, 0.9, 0.7), MAX) == pytest.approx(0.81)
    assert fuse(PairScores(0.95, 0.1, 0.5), MAX) == pytest.approx(0.95)


def test_missing_scores_contribute_nothing() -> None:
    assert fuse(PairScores(0.3, None, None), MAX) == pytest.approx(0.3)
    assert fuse(PairScores(None, None, None), MAX) == 0.0
    assert contributions(PairScores(0.5, None, 1.0), MAX) == {"winnow": 0.5, "embed": 0.8}


def test_weighted_max_is_capped_at_one() -> None:
    heavy = FusionParams("weighted_max", 2.0, 1.0, 1.0)

    assert fuse(PairScores(0.9, 0.0, 0.0), heavy) == 1.0


def test_logistic() -> None:
    params = FusionParams("logistic", 4.0, 2.0, 1.0, bias=-3.0)

    assert fuse(PairScores(1.0, 0.5, 0.0), params) == pytest.approx(1 / (1 + math.exp(-2.0)))
    assert fuse(PairScores(None, None, None), params) == pytest.approx(1 / (1 + math.exp(3.0)))


def test_threshold_is_inclusive() -> None:
    assert is_flagged(0.75, 0.75)
    assert not is_flagged(0.7499, 0.75)
