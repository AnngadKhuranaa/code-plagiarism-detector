# Detection benchmark

Generated 2026-12-08 06:21 UTC by `python -m eval.run_benchmark`.

## Dataset

325 submissions: the independent solutions in `samples/` (cpp: 12, python: 13) and 2 synthetic variants of each at every level L1 to L6 (cumulative; see `eval/obfuscate.py`). Every variant was checked to behave exactly like its original.

300 copy pairs (original and variant, L1: 50, L2: 50, L3: 50, L4: 50, L5: 50, L6: 50) and 23661 pairs of independent work. Two variants of one original, and an L6 variant with the solution it borrowed from, are left out.

No openly licensed plagiarism dataset exists for C++ or Python; IR-Plag (Apache-2.0) and ConPlag (CC BY 4.0) are Java only, for when Java is supported.

## Detectors and fusion

Two-fold cross-validation grouped by original: thresholds and weights are chosen on one half of the originals and measured on the other. Thresholds target precision 95%; the configured fusion (the defaults before this run) keeps its own threshold 0.75.

| Method | PR-AUC | Precision | Recall |
|---|---|---|---|
| winnow | 0.960 | 97% | 89% |
| ast | 0.965 | 93% | 90% |
| embed | 0.471 | 73% | 43% |
| configured fusion (weighted_max) | 0.560 | 8% | 61% |
| fitted fusion (logistic) | 0.978 | 95% | 93% |

### Recall by obfuscation level (at each method's threshold)

| Method | L1 | L2 | L3 | L4 | L5 | L6 |
|---|---|---|---|---|---|---|
| winnow | 100% | 100% | 100% | 100% | 100% | 32% |
| ast | 100% | 100% | 100% | 100% | 100% | 40% |
| embed | 100% | 100% | 60% | 0% | 0% | 0% |
| configured fusion (weighted_max) | 100% | 100% | 100% | 44% | 20% | 4% |
| fitted fusion (logistic) | 100% | 100% | 100% | 100% | 100% | 56% |

### PR-AUC by obfuscation level (that level's copies against all independent pairs)

| Method | L1 | L2 | L3 | L4 | L5 | L6 |
|---|---|---|---|---|---|---|
| winnow | 1.000 | 1.000 | 1.000 | 1.000 | 0.994 | 0.441 |
| ast | 1.000 | 1.000 | 1.000 | 1.000 | 0.999 | 0.460 |
| embed | 1.000 | 1.000 | 0.611 | 0.007 | 0.007 | 0.005 |
| configured fusion (weighted_max) | 1.000 | 1.000 | 1.000 | 0.134 | 0.007 | 0.005 |
| fitted fusion (logistic) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.665 |

## Fitted fusion (now the default in `core/config.py`)

Logistic regression on all pairs, class-balanced, with weights constrained to be zero or positive (a detector that fits a negative weight is dropped): `final = sigmoid(-3.5441 + 6.5137·winnow + 6.4613·ast + 0.0·embed)`, flagged at `final ≥ 0.5684` (precision 95% on this data).

## Check on the hand-made copies in samples/

The planted copies in `samples/` were obfuscated by hand, not by `eval/obfuscate.py`, so they test whether the fusion generalises.

| Batch | Fusion | Copies caught | False positives |
|---|---|---|---|
| cpp | previous | 9 of 9 | 28 |
| cpp | fitted | 9 of 9 | 0 |
| python | previous | 9 of 9 | 3: aisha–sofia, fatima–lena, nadia–sofia |
| python | fitted | 9 of 9 | 0 |

## Candidate generation

Shared fingerprints (M = 5) plus K = 10 nearest neighbours would score 15184 of 26286 pairs. Share of copies among them: L1 100%, L2 100%, L3 100%, L4 100%, L5 100%, L6 100%.

## Runtime

10.6 s per 100 submissions for parsing, fingerprints, AST profiles and embeddings on this machine's CPU.

## Limitations

- All originals were written by one author for two small assignments, so independent solutions are more alike in style than a real class.
- Synthetic obfuscation is rule-based; real students mix and invent transformations.
- Thresholds target a precision on this data; prevalence in a real class differs.
