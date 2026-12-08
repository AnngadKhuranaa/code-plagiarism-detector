"""Benchmark (SPEC 8): how well each detector and the fusion find synthetic plagiarism.

    python -m eval.run_benchmark [--variants N] [--target-precision P]
                                 [--update-config] [--no-db]

Scores are computed with the same detection functions, parameters and starter-code
exclusion as the batch pipeline. Fusion weights are fitted by logistic regression
with non-negative weights and evaluated with two-fold cross-validation grouped by
original solution, so every reported number comes from originals the model did not
see. The final fusion is then
refitted on all pairs; ``--update-config`` writes it into core/config.py as the new
defaults. Results go to the eval_runs table and eval/reports/benchmark.md.
"""

import argparse
import json
import re
import time
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np

from core.config import REPO_ROOT, Settings, get_settings
from detection.ast_profile import SubtreeProfile, build_profile
from detection.embeddings import Embedder, Vector, chunk_source, embed_score, pool
from detection.fusion import FusionParams, PairScores, fuse
from detection.normalize import normalize_tree, parse_source
from detection.scoring import ast_score, winnow_score
from detection.starter import (
    exclude_starter,
    starter_chunk_texts,
    starter_hashes,
    starter_subtree_hashes,
)
from detection.winnow import winnow
from eval.dataset import (
    SAMPLES,
    BenchSubmission,
    LabelledPair,
    Task,
    build_suite,
    labelled_pairs,
    load_sample_tasks,
)
from eval.metrics import (
    Confusion,
    LogisticModel,
    average_precision,
    fit_non_negative,
    threshold_for_precision,
)
from eval.obfuscate import LEVELS

REPORT = Path(__file__).resolve().parent / "reports" / "benchmark.md"
DETECTORS = ("winnow", "ast", "embed")


@dataclass(frozen=True)
class Features:
    hashes: frozenset[int]
    profile: SubtreeProfile
    vector: Vector | None


@dataclass
class Scored:
    pairs: list[LabelledPair]
    scores: np.ndarray  # (pairs, 3): winnow, ast, embed

    def labels(self) -> list[bool]:
        return [p.positive for p in self.pairs]


def extract_features(
    submissions: Sequence[BenchSubmission], task: Task, settings: Settings, embedder: Embedder
) -> dict[str, Features]:
    """Fingerprints, AST profile and pooled embedding of each submission, as the pipeline does."""
    language = task.language
    hashes_out = starter_hashes(task.starter, language, settings.winnow_k)
    subtrees_out = starter_subtree_hashes(task.starter, language, settings.ast_min_subtree_nodes)
    chunks_out = starter_chunk_texts(task.starter, language, settings.embed_canonical_names)
    partial: dict[str, tuple[frozenset[int], SubtreeProfile, list[str]]] = {}
    for sub in submissions:
        tree = parse_source(sub.source, language)
        fingerprints = winnow(
            normalize_tree(tree, language).tokens, settings.winnow_k, settings.winnow_w
        )
        chunks = chunk_source(
            tree,
            sub.source,
            language,
            settings.embed_min_chunk_tokens,
            settings.embed_canonical_names,
            chunks_out,
        )
        partial[sub.key] = (
            frozenset(fp.hash for fp in exclude_starter(fingerprints, hashes_out)),
            build_profile(
                [(sub.filename, tree)], language, settings.ast_min_subtree_nodes, subtrees_out
            ),
            [c.text for c in chunks],
        )
    # One embedding call per task, so the model batches across submissions.
    texts = [(key, text) for key, (_, _, chunk_texts) in partial.items() for text in chunk_texts]
    embedded = embedder.embed([text for _, text in texts]) if texts else []
    by_key = defaultdict(list)
    for (key, _), result in zip(texts, embedded, strict=True):
        by_key[key].append(result)
    return {
        key: Features(hashes, profile, pool(by_key[key]))
        for key, (hashes, profile, _) in partial.items()
    }


def pair_scores(a: Features, b: Features) -> tuple[float, float, float]:
    shared = len(a.hashes & b.hashes)
    embed = (
        embed_score(a.vector, b.vector) if a.vector is not None and b.vector is not None else 0.0
    )
    return (
        winnow_score(shared, len(a.hashes), len(b.hashes)),
        ast_score(a.profile, b.profile),
        embed,
    )


def score_pairs(pairs: list[LabelledPair], features: dict[str, Features]) -> Scored:
    matrix = np.array([pair_scores(features[p.a.key], features[p.b.key]) for p in pairs])
    return Scored(pairs, matrix.reshape(len(pairs), 3))


def candidate_pairs(
    submissions: Sequence[BenchSubmission], features: dict[str, Features], settings: Settings
) -> set[frozenset[str]]:
    """Pairs the pipeline's candidate generation would score (exact search here)."""
    keys = [s.key for s in submissions]
    found = {
        frozenset((a, b))
        for a, b in combinations(keys, 2)
        if len(features[a].hashes & features[b].hashes)
        >= settings.candidate_min_shared_fingerprints
    }
    with_vectors = [k for k in keys if features[k].vector is not None]
    if len(with_vectors) > 1:
        matrix = np.stack([features[k].vector for k in with_vectors])  # type: ignore[misc]
        similarity = matrix @ matrix.T
        np.fill_diagonal(similarity, -np.inf)
        k = min(settings.candidate_top_k_neighbours, len(with_vectors) - 1)
        for i, row in enumerate(similarity):
            for j in np.argsort(-row)[:k]:
                found.add(frozenset((with_vectors[i], with_vectors[j])))
    return found


@dataclass
class MethodResult:
    name: str
    average_precision: float
    confusion: Confusion
    by_level: dict[str, dict[str, float]] = field(default_factory=dict)


def _level_breakdown(
    pairs: list[LabelledPair], scores: np.ndarray, flagged: np.ndarray
) -> dict[str, dict[str, float]]:
    negatives = np.array([not p.positive for p in pairs])
    result = {}
    for level in LEVELS:
        mine = np.array([p.positive and p.level == level for p in pairs])
        if not mine.any():
            continue
        keep = mine | negatives
        result[level] = {
            "recall": float(flagged[mine].mean()),
            "average_precision": average_precision(scores[keep].tolist(), mine[keep].tolist()),
        }
    return result


def _folds(pairs: list[LabelledPair]) -> list[np.ndarray]:
    """Two folds grouped by original: a pair belongs to a fold only if both sides do."""
    families = sorted(
        {(p.a.task, p.a.family) for p in pairs} | {(p.b.task, p.b.family) for p in pairs}
    )
    fold_of = {family: i % 2 for i, family in enumerate(families)}
    return [
        np.array(
            [
                fold_of[(p.a.task, p.a.family)] == f and fold_of[(p.b.task, p.b.family)] == f
                for p in pairs
            ]
        )
        for f in (0, 1)
    ]


def cross_validate(
    scored: Scored, target_precision: float, previous: FusionParams, previous_threshold: float
) -> list[MethodResult]:
    """Out-of-fold results for each detector alone, the old fusion and fitted fusion."""
    labels = np.array(scored.labels())
    folds = _folds(scored.pairs)
    methods: dict[str, Any] = {name: i for i, name in enumerate(DETECTORS)}
    methods[f"configured fusion ({previous.method})"] = "previous"
    methods["fitted fusion (logistic)"] = "logistic"
    results = []
    for name, kind in methods.items():
        test_scores = np.zeros(len(labels))
        flagged = np.zeros(len(labels), dtype=bool)
        tested = np.zeros(len(labels), dtype=bool)
        for f, test in enumerate(folds):
            train = folds[1 - f]
            if kind == "previous":
                values = np.array([fuse(PairScores(*row), previous) for row in scored.scores])
                threshold: float | None = previous_threshold
            elif kind == "logistic":
                model = fit_non_negative(scored.scores[train], labels[train].tolist())
                values = model.predict(scored.scores)
                threshold = threshold_for_precision(
                    values[train].tolist(), labels[train].tolist(), target_precision
                )
            else:
                values = scored.scores[:, kind]
                threshold = threshold_for_precision(
                    values[train].tolist(), labels[train].tolist(), target_precision
                )
            test_scores[test] = values[test]
            flagged[test] = values[test] >= (threshold if threshold is not None else np.inf)
            tested |= test
        pairs = [p for p, t in zip(scored.pairs, tested, strict=True) if t]
        results.append(
            MethodResult(
                name,
                average_precision(test_scores[tested].tolist(), labels[tested].tolist()),
                Confusion(
                    int((flagged & labels & tested).sum()),
                    int((flagged & ~labels & tested).sum()),
                    int((~flagged & labels & tested).sum()),
                ),
                _level_breakdown(pairs, test_scores[tested], flagged[tested]),
            )
        )
    return results


@dataclass
class BenchmarkResult:
    dataset: dict[str, Any]
    methods: list[MethodResult]
    model: LogisticModel
    threshold: float
    target_precision: float
    previous: dict[str, Any]
    samples: dict[str, Any]
    candidates: dict[str, Any]
    seconds_per_100: float

    def fusion(self) -> dict[str, Any]:
        winnow_w, ast_w, embed_w = self.model.weights
        return {
            "method": "logistic",
            "weight_winnow": round(winnow_w, 4),
            "weight_ast": round(ast_w, 4),
            "weight_embed": round(embed_w, 4),
            "bias": round(self.model.bias, 4),
            "threshold": round(self.threshold, 4),
            "target_precision": self.target_precision,
        }

    def metrics(self) -> dict[str, Any]:
        return {
            "methods": [
                {
                    "name": m.name,
                    "average_precision": round(m.average_precision, 4),
                    "precision": round(m.confusion.precision, 4),
                    "recall": round(m.confusion.recall, 4),
                    "by_level": {
                        level: {k: round(v, 4) for k, v in values.items()}
                        for level, values in m.by_level.items()
                    },
                }
                for m in self.methods
            ],
            "samples": self.samples,
            "candidates": self.candidates,
            "seconds_per_100_submissions": round(self.seconds_per_100, 1),
        }


def _sample_check(
    settings: Settings,
    embedder: Embedder,
    params: dict[str, FusionParams],
    thresholds: dict[str, float],
) -> dict[str, Any]:
    """The fitted fusion on the hand-made copies in samples/: a test it was not fitted on."""
    truth = json.loads((SAMPLES / "ground_truth.json").read_text())
    tasks = {t.name: t for t in load_sample_tasks()}
    result: dict[str, Any] = {}
    for name, spec in sorted(truth.items()):
        task = tasks[name]
        folder = SAMPLES / name / "submissions"
        subs = []
        for student in sorted(p.name for p in folder.iterdir() if p.is_dir()):
            [file] = [f for f in (folder / student).iterdir() if f.is_file()]
            subs.append(
                BenchSubmission(
                    student, name, task.language, student, "", file.name, file.read_text()
                )
            )
        features = extract_features(subs, task, settings, embedder)
        planted = {frozenset((c["a"], c["b"])) for c in spec["copies"]}
        per_method = {}
        for label, fusion in params.items():
            flagged = set()
            for a, b in combinations(subs, 2):
                value = fuse(PairScores(*pair_scores(features[a.key], features[b.key])), fusion)
                if value >= thresholds[label]:
                    flagged.add(frozenset((a.key, b.key)))
            per_method[label] = {
                "caught": len(planted & flagged),
                "planted": len(planted),
                "false_positives": sorted("–".join(sorted(p)) for p in flagged - planted),
            }
        result[name] = per_method
    return result


def run_benchmark(
    settings: Settings,
    embedder: Embedder,
    variants_per_level: int = 2,
    target_precision: float = 0.95,
    tasks: list[Task] | None = None,
    check_samples: bool = True,
) -> BenchmarkResult:
    tasks = tasks if tasks is not None else load_sample_tasks()
    suite = build_suite(tasks, variants_per_level)
    pairs, features = [], {}
    started = time.monotonic()
    candidates: set[frozenset[str]] = set()
    for task in tasks:
        mine = [s for s in suite if s.task == task.name]
        found = extract_features(mine, task, settings, embedder)
        features.update(found)
        candidates |= candidate_pairs(mine, found, settings)
        pairs += labelled_pairs(mine)
    seconds_per_100 = (time.monotonic() - started) / len(suite) * 100
    scored = score_pairs(pairs, features)
    labels = scored.labels()

    previous = FusionParams(
        settings.fusion_method,
        settings.fusion_weight_winnow,
        settings.fusion_weight_ast,
        settings.fusion_weight_embed,
        settings.fusion_bias,
    )
    methods = cross_validate(scored, target_precision, previous, settings.flag_threshold)
    model = fit_non_negative(scored.scores, labels)
    fitted = model.predict(scored.scores)
    threshold = threshold_for_precision(fitted.tolist(), labels, target_precision)
    if threshold is None:
        raise RuntimeError(f"no threshold reaches precision {target_precision}")
    winnow_w, ast_w, embed_w = model.weights
    new = FusionParams("logistic", winnow_w, ast_w, embed_w, model.bias)

    positives = [p for p in pairs if p.positive]
    candidate_recall = {
        level: float(
            np.mean(
                [frozenset((p.a.key, p.b.key)) in candidates for p in positives if p.level == level]
            )
        )
        for level in LEVELS
    }
    all_pairs = sum(
        len(list(combinations([s for s in suite if s.task == t.name], 2))) for t in tasks
    )
    dataset = {
        "source": "synthetic variants of the independent solutions in samples/",
        "tasks": {
            t.name: {"language": t.language.value, "originals": len(t.originals)} for t in tasks
        },
        "variants_per_level": variants_per_level,
        "submissions": len(suite),
        "positive_pairs": len(positives),
        "negative_pairs": len(pairs) - len(positives),
        "levels": {level: sum(p.level == level for p in positives) for level in LEVELS},
    }
    return BenchmarkResult(
        dataset=dataset,
        methods=methods,
        model=model,
        threshold=threshold,
        target_precision=target_precision,
        previous={
            "method": previous.method,
            "weights": [previous.weight_winnow, previous.weight_ast, previous.weight_embed],
            "threshold": settings.flag_threshold,
        },
        samples=_sample_check(
            settings,
            embedder,
            {"previous": previous, "fitted": new},
            {"previous": settings.flag_threshold, "fitted": threshold},
        )
        if check_samples
        else {},
        candidates={
            "recall_by_level": {k: round(v, 4) for k, v in candidate_recall.items()},
            "pairs_checked": len(candidates),
            "pairs_possible": all_pairs,
        },
        seconds_per_100=seconds_per_100,
    )


def _percent(value: float) -> str:
    return f"{100 * value:.0f}%"


def render_report(result: BenchmarkResult, settings: Settings) -> str:
    d, f = result.dataset, result.fusion()
    lines = [
        "# Detection benchmark",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `python -m eval.run_benchmark`.",
        "",
        "## Dataset",
        "",
        f"{d['submissions']} submissions: the independent solutions in `samples/` "
        f"({', '.join(f'{k}: {v["originals"]}' for k, v in d['tasks'].items())}) and "
        f"{d['variants_per_level']} synthetic variants of each at every level L1 to L6 "
        "(cumulative; see `eval/obfuscate.py`). Every variant was checked to behave exactly "
        "like its original.",
        "",
        f"{d['positive_pairs']} copy pairs (original and variant, "
        + ", ".join(f"{k}: {v}" for k, v in d["levels"].items())
        + f") and {d['negative_pairs']} pairs of independent work. Two variants of one "
        "original, and an L6 variant with the solution it borrowed from, are left out.",
        "",
        "No openly licensed plagiarism dataset exists for C++ or Python; IR-Plag "
        "(Apache-2.0) and ConPlag (CC BY 4.0) are Java only, for when Java is supported.",
        "",
        "## Detectors and fusion",
        "",
        "Two-fold cross-validation grouped by original: thresholds and weights are chosen on "
        "one half of the originals and measured on the other. Thresholds target "
        f"precision {_percent(result.target_precision)}; the configured fusion (the defaults "
        f"before this run) keeps its own threshold {result.previous['threshold']}.",
        "",
        "| Method | PR-AUC | Precision | Recall |",
        "|---|---|---|---|",
    ]
    for m in result.methods:
        lines.append(
            f"| {m.name} | {m.average_precision:.3f} | {_percent(m.confusion.precision)} | "
            f"{_percent(m.confusion.recall)} |"
        )
    lines += [
        "",
        "### Recall by obfuscation level (at each method's threshold)",
        "",
        "| Method | " + " | ".join(LEVELS) + " |",
        "|---|" + "---|" * len(LEVELS),
    ]
    for m in result.methods:
        lines.append(
            f"| {m.name} | "
            + " | ".join(_percent(m.by_level[level]["recall"]) for level in LEVELS)
            + " |"
        )
    lines += [
        "",
        "### PR-AUC by obfuscation level (that level's copies against all independent pairs)",
        "",
        "| Method | " + " | ".join(LEVELS) + " |",
        "|---|" + "---|" * len(LEVELS),
    ]
    for m in result.methods:
        lines.append(
            f"| {m.name} | "
            + " | ".join(f"{m.by_level[level]['average_precision']:.3f}" for level in LEVELS)
            + " |"
        )
    lines += [
        "",
        "## Fitted fusion (now the default in `core/config.py`)",
        "",
        "Logistic regression on all pairs, class-balanced, with weights constrained to be "
        "zero or positive (a detector that fits a negative weight is dropped): "
        f"`final = sigmoid({f['bias']} + {f['weight_winnow']}·winnow + {f['weight_ast']}·ast "
        f"+ {f['weight_embed']}·embed)`, flagged at `final ≥ {f['threshold']}` "
        f"(precision {_percent(result.target_precision)} on this data).",
        "",
    ]
    if result.samples:
        lines += [
            "## Check on the hand-made copies in samples/",
            "",
            "The planted copies in `samples/` were obfuscated by hand, not by "
            "`eval/obfuscate.py`, so they test whether the fusion generalises.",
            "",
            "| Batch | Fusion | Copies caught | False positives |",
            "|---|---|---|---|",
        ]
        for batch, per in result.samples.items():
            for label, values in per.items():
                fps = values["false_positives"]
                lines.append(
                    f"| {batch} | {label} | {values['caught']} of {values['planted']} | "
                    f"{len(fps)}{': ' + ', '.join(fps) if fps and len(fps) <= 4 else ''} |"
                )
        lines.append("")
    c = result.candidates
    lines += [
        "## Candidate generation",
        "",
        f"Shared fingerprints (M = {settings.candidate_min_shared_fingerprints}) plus "
        f"K = {settings.candidate_top_k_neighbours} nearest neighbours would score "
        f"{c['pairs_checked']} of {c['pairs_possible']} pairs. Share of copies among them: "
        + ", ".join(f"{k} {_percent(v)}" for k, v in c["recall_by_level"].items())
        + ".",
        "",
        "## Runtime",
        "",
        f"{result.seconds_per_100:.1f} s per 100 submissions for parsing, fingerprints, "
        "AST profiles and embeddings on this machine's CPU.",
        "",
        "## Limitations",
        "",
        "- All originals were written by one author for two small assignments, so "
        "independent solutions are more alike in style than a real class.",
        "- Synthetic obfuscation is rule-based; real students mix and invent transformations.",
        "- Thresholds target a precision on this data; prevalence in a real class differs.",
        "",
    ]
    return "\n".join(lines)


def update_config_defaults(fusion: dict[str, Any], config: Path, env_example: Path) -> None:
    """Write the fitted fusion into the code defaults and .env.example."""
    values = {
        "fusion_method": f'"{fusion["method"]}"',
        "fusion_weight_winnow": str(fusion["weight_winnow"]),
        "fusion_weight_ast": str(fusion["weight_ast"]),
        "fusion_weight_embed": str(fusion["weight_embed"]),
        "fusion_bias": str(fusion["bias"]),
    }
    text = config.read_text()
    for name, value in values.items():
        text, count = re.subn(
            rf"^(    {name}: [^=\n]+= )[^#\n]*?(\s*(#.*)?)$",
            rf"\g<1>{value}\g<2>",
            text,
            flags=re.M,
        )
        if count != 1:
            raise RuntimeError(f"could not update {name} in {config}")
    text, count = re.subn(
        r"^(    flag_threshold: float = Field\()[-\d.e]+",
        rf"\g<1>{fusion['threshold']}",
        text,
        flags=re.M,
    )
    if count != 1:
        raise RuntimeError("could not update flag_threshold")
    config.write_text(text)

    env = env_example.read_text()
    for name, value in {**values, "flag_threshold": str(fusion["threshold"])}.items():
        env = re.sub(
            rf"^DOPPEL_{name.upper()}=.*$",
            f"DOPPEL_{name.upper()}={value.strip(chr(34))}",
            env,
            flags=re.M,
        )
    env_example.write_text(env)


def store(result: BenchmarkResult, report: str) -> int:
    from sqlalchemy.orm import Session

    from core.db import get_engine
    from core.models import EvalRun

    with Session(get_engine()) as session:
        run = EvalRun(
            dataset=result.dataset, metrics=result.metrics(), fusion=result.fusion(), report=report
        )
        session.add(run)
        session.commit()
        return run.id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--variants", type=int, default=2, help="variants per original and level")
    parser.add_argument("--target-precision", type=float, default=0.95)
    parser.add_argument("--update-config", action="store_true", help="write the fitted defaults")
    parser.add_argument("--no-db", action="store_true", help="do not store the run")
    args = parser.parse_args()

    from jobs.embedder import get_embedder

    settings = get_settings()
    result = run_benchmark(settings, get_embedder(settings), args.variants, args.target_precision)
    report = render_report(result, settings)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(report)
    print(report)
    if not args.no_db:
        print(f"Stored as eval run {store(result, report)}")
    if args.update_config:
        update_config_defaults(
            result.fusion(),
            REPO_ROOT / "backend" / "core" / "config.py",
            REPO_ROOT / ".env.example",
        )
        print("Updated the fusion defaults in core/config.py and .env.example")


if __name__ == "__main__":
    main()
