"""Ranking metrics and logistic-regression fusion for the benchmark (SPEC 8).

Written with numpy rather than scikit-learn: the benchmark needs average precision,
a precision-targeted threshold and a three-feature logistic regression, which is
about forty lines here versus a 100 MB dependency (scikit-learn plus scipy).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

Array = npt.NDArray[np.float64]


def average_precision(scores: Sequence[float], labels: Sequence[bool]) -> float:
    """Area under the precision-recall curve, as a step function (sklearn's definition).

    Tied scores form one threshold, so the order of ties cannot change the result.
    """
    y = np.asarray(labels, dtype=bool)
    if not y.any():
        return 0.0
    s = np.asarray(scores, dtype=np.float64)
    order = np.argsort(-s, kind="stable")
    s, y = s[order], y[order]
    last_of_tie = np.r_[s[1:] != s[:-1], True]
    true_positives = np.cumsum(y)[last_of_tie]
    flagged = np.arange(1, len(s) + 1)[last_of_tie]
    precision = true_positives / flagged
    recall = true_positives / y.sum()
    return float(np.sum(np.diff(np.r_[0.0, recall]) * precision))


@dataclass(frozen=True)
class Confusion:
    true_positives: int
    false_positives: int
    false_negatives: int

    @property
    def precision(self) -> float:
        flagged = self.true_positives + self.false_positives
        return self.true_positives / flagged if flagged else 1.0

    @property
    def recall(self) -> float:
        actual = self.true_positives + self.false_negatives
        return self.true_positives / actual if actual else 0.0


def confusion(scores: Sequence[float], labels: Sequence[bool], threshold: float) -> Confusion:
    flagged = np.asarray(scores) >= threshold
    y = np.asarray(labels, dtype=bool)
    return Confusion(int(np.sum(flagged & y)), int(np.sum(flagged & ~y)), int(np.sum(~flagged & y)))


def threshold_for_precision(
    scores: Sequence[float], labels: Sequence[bool], target: float
) -> float | None:
    """The lowest threshold whose precision is at least ``target``: most recall allowed.

    None if no threshold reaches the target.
    """
    for threshold in np.unique(np.asarray(scores, dtype=np.float64)):
        if confusion(scores, labels, float(threshold)).precision >= target:
            return float(threshold)  # unique() is ascending: the first hit is the lowest
    return None


@dataclass(frozen=True)
class LogisticModel:
    weights: tuple[float, ...]
    bias: float

    def predict(self, features: npt.ArrayLike) -> Array:
        x = np.asarray(features, dtype=np.float64)
        logits: Array = x @ np.asarray(self.weights, dtype=np.float64) + self.bias
        result: Array = 1.0 / (1.0 + np.exp(-logits))
        return result


def fit_logistic(
    features: npt.ArrayLike, labels: Sequence[bool], l2: float = 1e-3, iterations: int = 50
) -> LogisticModel:
    """Class-balanced, L2-regularised logistic regression by Newton's method.

    Positives and negatives get equal total weight, so a few hundred copies are not
    drowned out by thousands of unrelated pairs. The bias is not regularised.
    """
    x = np.asarray(features, dtype=np.float64)
    y = np.asarray(labels, dtype=np.float64)
    if x.ndim != 2 or len(x) != len(y) or y.min() == y.max():
        raise ValueError("need a 2-d feature matrix and both classes")
    design = np.c_[x, np.ones(len(x))]
    weight = np.where(y == 1, 0.5 / y.mean(), 0.5 / (1 - y.mean()))
    penalty = l2 * np.diag([1.0] * x.shape[1] + [0.0])
    beta = np.zeros(design.shape[1])
    for _ in range(iterations):
        p = 1.0 / (1.0 + np.exp(-(design @ beta)))
        gradient = design.T @ (weight * (p - y)) / len(y) + penalty @ beta
        hessian = (design.T * (weight * p * (1 - p))) @ design / len(y) + penalty
        step = np.linalg.solve(hessian, gradient)
        beta -= step
        if np.max(np.abs(step)) < 1e-10:
            break
    return LogisticModel(tuple(float(b) for b in beta[:-1]), float(beta[-1]))


def fit_non_negative(
    features: npt.ArrayLike, labels: Sequence[bool], l2: float = 1e-3
) -> LogisticModel:
    """Logistic regression whose weights are all zero or positive.

    A detector's similarity must never count against flagging a pair. When a fit
    gives a feature a negative weight, that feature carries no independent signal
    on this data (it only nudges the boundary), so it is dropped and the rest refitted.
    """
    x = np.asarray(features, dtype=np.float64)
    active = list(range(x.shape[1]))
    while True:
        model = fit_logistic(x[:, active], labels, l2)
        negative = [i for i, w in zip(active, model.weights, strict=True) if w < 0]
        if not negative:
            weights = [0.0] * x.shape[1]
            for i, w in zip(active, model.weights, strict=True):
                weights[i] = w
            return LogisticModel(tuple(weights), model.bias)
        active = [i for i in active if i not in negative]
        if not active:
            raise ValueError("no feature has a positive association with the labels")
