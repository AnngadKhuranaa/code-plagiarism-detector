"""Score fusion and flagging (SPEC 7.8).

Weights, bias and threshold come from configuration for now; the benchmark
(SPEC 8) will fit them. A detector that has no score for a pair (for example no
embedding because a submission had no code) contributes nothing.
"""

import math
from dataclasses import dataclass
from typing import Literal

FusionMethod = Literal["weighted_max", "logistic"]


@dataclass(frozen=True)
class PairScores:
    winnow: float | None
    ast: float | None
    embed: float | None


@dataclass(frozen=True)
class FusionParams:
    method: FusionMethod
    weight_winnow: float
    weight_ast: float
    weight_embed: float
    bias: float = 0.0


def contributions(scores: PairScores, params: FusionParams) -> dict[str, float]:
    """Each available detector's weighted score, keyed by detector name."""
    weighted = {
        "winnow": (scores.winnow, params.weight_winnow),
        "ast": (scores.ast, params.weight_ast),
        "embed": (scores.embed, params.weight_embed),
    }
    return {name: score * weight for name, (score, weight) in weighted.items() if score is not None}


def fuse(scores: PairScores, params: FusionParams) -> float:
    """One score in [0, 1].

    ``weighted_max``: the strongest single piece of weighted evidence. A copy only
    has to be caught by one detector, so evidence is not averaged away.
    ``logistic``: sigmoid(bias + sum of weighted scores), for fitted weights.
    """
    parts = contributions(scores, params)
    if params.method == "weighted_max":
        return min(max(parts.values(), default=0.0), 1.0)
    return 1.0 / (1.0 + math.exp(-(params.bias + sum(parts.values()))))


def is_flagged(final_score: float, threshold: float) -> bool:
    return final_score >= threshold
