"""Benchmark data (SPEC 8): original solutions, generated variants and labelled pairs.

Originals are the independent solutions in samples/ (every submission that the
answer key does not list as a copy). Each original gets synthetic variants at every
level; every original is also an unrelated negative for every other.

Pairs are labelled:
* positive, with the variant's level: an original and one of its variants;
* negative: submissions descending from different originals;
* left out: two variants of the same original (their level is ambiguous) and an L6
  variant with its donor's family (it really does contain the donor's code).
"""

import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from detection.normalize import SourceLanguage
from eval.obfuscate import LEVELS, interface_names, obfuscate

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


@dataclass(frozen=True)
class Task:
    name: str
    language: SourceLanguage
    starter: str
    originals: dict[str, tuple[str, str]]  # student -> (file name, source)


@dataclass(frozen=True)
class BenchSubmission:
    key: str
    task: str
    language: SourceLanguage
    family: str  # the original this descends from
    level: str  # "L0" for an original
    filename: str
    source: str
    donor: str | None = None  # L6 only: whose functions were borrowed


@dataclass(frozen=True)
class LabelledPair:
    a: BenchSubmission
    b: BenchSubmission
    positive: bool
    level: str | None  # the variant's level for a positive pair


def load_sample_tasks(samples: Path = SAMPLES) -> list[Task]:
    truth = json.loads((samples / "ground_truth.json").read_text())
    tasks = []
    for name, spec in sorted(truth.items()):
        copies = {c["b"] for c in spec["copies"]}
        folder = samples / name / "submissions"
        originals = {}
        for student_dir in sorted(p for p in folder.iterdir() if p.is_dir()):
            if student_dir.name in copies:
                continue
            [file] = [f for f in student_dir.iterdir() if f.is_file()]
            originals[student_dir.name] = (file.name, file.read_text())
        language = SourceLanguage(spec["language"])
        tasks.append(Task(name, language, (samples / spec["starter"]).read_text(), originals))
    return tasks


def build_suite(tasks: list[Task], variants_per_level: int = 2) -> list[BenchSubmission]:
    """Originals plus ``variants_per_level`` seeded variants of each at every level."""
    suite = []
    for task in tasks:
        keep = interface_names(task.starter, task.language)
        students = sorted(task.originals)
        for index, student in enumerate(students):
            filename, source = task.originals[student]
            suite.append(
                BenchSubmission(student, task.name, task.language, student, "L0", filename, source)
            )
            for level in LEVELS:
                for copy in range(variants_per_level):
                    donor = students[(index + 1 + copy) % len(students)] if level == "L6" else None
                    variant = obfuscate(
                        source,
                        task.language,
                        level,
                        seed=copy,
                        keep=keep,
                        donor=task.originals[donor][1] if donor else None,
                    )
                    suite.append(
                        BenchSubmission(
                            f"{student}_{level}_{copy}",
                            task.name,
                            task.language,
                            student,
                            level,
                            filename,
                            variant,
                            donor,
                        )
                    )
    return suite


def labelled_pairs(suite: list[BenchSubmission]) -> list[LabelledPair]:
    pairs = []
    for a, b in combinations(suite, 2):
        if a.task != b.task:
            continue
        if a.family == b.family:
            if "L0" not in (a.level, b.level):
                continue  # two variants of one original
            variant = b if a.level == "L0" else a
            pairs.append(LabelledPair(a, b, True, variant.level))
        elif a.donor == b.family or b.donor == a.family or (a.donor and a.donor == b.donor):
            continue  # shares the borrowed half of an L6 variant
        else:
            pairs.append(LabelledPair(a, b, False, None))
    return pairs
