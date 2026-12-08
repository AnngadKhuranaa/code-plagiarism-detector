import numpy as np
import pytest

from eval.metrics import (
    average_precision,
    confusion,
    fit_logistic,
    fit_non_negative,
    threshold_for_precision,
)


def test_average_precision_known_values() -> None:
    assert average_precision([0.9, 0.8, 0.7], [True, True, False]) == 1.0
    assert average_precision([0.9, 0.8, 0.7], [False, True, True]) == pytest.approx(
        (1 / 2 + 2 / 3) / 2
    )
    assert average_precision([0.1, 0.2], [False, False]) == 0.0


def test_average_precision_treats_ties_as_one_threshold() -> None:
    # Ties with a negative: precision 1/2 at that threshold whatever the order.
    assert average_precision([0.5, 0.5], [True, False]) == 0.5
    assert average_precision([0.5, 0.5], [False, True]) == 0.5


def test_confusion_and_threshold_for_precision() -> None:
    scores = [0.95, 0.9, 0.8, 0.7, 0.6, 0.2]
    labels = [True, True, False, True, False, False]

    found = confusion(scores, labels, 0.7)
    assert (found.true_positives, found.false_positives, found.false_negatives) == (3, 1, 0)
    assert found.precision == 0.75 and found.recall == 1.0
    assert threshold_for_precision(scores, labels, 1.0) == 0.9
    assert threshold_for_precision(scores, labels, 0.75) == 0.7
    assert threshold_for_precision([0.5], [False], 0.9) is None


def test_logistic_regression_separates_and_balances_classes() -> None:
    rng = np.random.default_rng(0)
    copies = rng.normal([0.8, 0.1], 0.05, size=(30, 2))
    unrelated = rng.normal([0.1, 0.1], 0.05, size=(600, 2))  # 20 times more negatives
    x = np.vstack([copies, unrelated])
    y = [True] * 30 + [False] * 600

    model = fit_logistic(x, y)

    assert model.weights[0] > 5 and abs(model.weights[1]) < model.weights[0] / 2
    assert average_precision(model.predict(x).tolist(), y) == pytest.approx(1.0)
    assert model.predict([[0.8, 0.1]])[0] > 0.9 and model.predict([[0.1, 0.1]])[0] < 0.1


def test_logistic_regression_needs_both_classes() -> None:
    with pytest.raises(ValueError):
        fit_logistic([[0.1], [0.2]], [True, True])


def test_non_negative_fit_drops_features_that_count_against() -> None:
    rng = np.random.default_rng(1)
    signal = np.r_[rng.normal(0.8, 0.1, 40), rng.normal(0.2, 0.1, 400)]
    # Higher for the negatives: an unconstrained fit gives it a negative weight.
    misleading = np.r_[rng.normal(0.85, 0.05, 40), rng.normal(0.9, 0.05, 400)]
    x = np.c_[signal, misleading]
    y = [True] * 40 + [False] * 400

    assert fit_logistic(x, y).weights[1] < 0
    model = fit_non_negative(x, y)
    assert model.weights[1] == 0.0 and model.weights[0] > 0
    with pytest.raises(ValueError):
        fit_non_negative(np.c_[misleading], y)
