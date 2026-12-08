"""The synthetic plagiarism generator: variants must behave like their originals."""

import random
from concurrent.futures import ThreadPoolExecutor

import pytest

from detection.normalize import SourceLanguage, normalize
from eval.dataset import Task, load_sample_tasks
from eval.obfuscate import (
    LEVELS,
    _cpp_for_to_while,
    _py_for_to_while,
    bound_names,
    interface_names,
    obfuscate,
    parses,
    rename_identifiers,
)
from tests.functional import COMPILER, cpp_problem, python_behaviour

TASKS = {task.name: task for task in load_sample_tasks()}
PY, CPP = SourceLanguage.PYTHON, SourceLanguage.CPP


def variants(task: Task, seed: int = 0) -> list[tuple[str, str, str]]:
    """(student, level, variant) for every original and level."""
    keep = interface_names(task.starter, task.language)
    students = sorted(task.originals)
    result = []
    for i, student in enumerate(students):
        source = task.originals[student][1]
        donor = task.originals[students[(i + 1) % len(students)]][1]
        for level in LEVELS:
            variant = obfuscate(
                source, task.language, level, seed, keep, donor if level == "L6" else None
            )
            result.append((student, level, variant))
    return result


def tokens(source: str, language: SourceLanguage) -> list[str]:
    return [t.value for t in normalize(source, language).tokens]


def test_python_variants_behave_like_their_originals() -> None:
    task = TASKS["python"]
    expected = {s: python_behaviour(src) for s, (_, src) in task.originals.items()}

    for student, level, variant in variants(task):
        assert parses(variant, PY), (student, level)
        assert python_behaviour(variant) == expected[student], (student, level)


@pytest.mark.skipif(COMPILER is None, reason="no C++ compiler")
def test_cpp_variants_compile_and_behave_like_their_originals() -> None:
    generated = variants(TASKS["cpp"])

    # Generous parallelism limit: macOS scans each new binary on its first run.
    with ThreadPoolExecutor(4) as pool:
        problems = list(pool.map(lambda job: cpp_problem(job[2]), generated))

    failures = [(s, level, p) for (s, level, _), p in zip(generated, problems, strict=True) if p]
    assert failures == []


@pytest.mark.parametrize("language", ["python", "cpp"])
def test_each_level_changes_what_it_claims(language: str) -> None:
    task = TASKS[language]
    lang = task.language
    keep = interface_names(task.starter, lang)
    for student, level, variant in variants(task):
        original = task.originals[student][1]
        assert variant != original
        same_tokens = tokens(variant, lang) == tokens(original, lang)
        if level in ("L1", "L2"):
            # Layout, comments and names only: the normalised token stream is unchanged.
            assert same_tokens, (student, level)
        else:
            assert not same_tokens, (student, level)
        if level != "L1":
            renamed = bound_names(original, lang) - bound_names(variant, lang)
            assert renamed, (student, level)  # some name was changed ...
            assert keep & bound_names(original, lang) <= bound_names(variant, lang)  # ... not these


def test_generation_is_deterministic_per_seed() -> None:
    task = TASKS["python"]
    source = task.originals["aisha"][1]
    keep = interface_names(task.starter, PY)

    first = obfuscate(source, PY, "L5", seed=0, keep=keep)

    assert obfuscate(source, PY, "L5", seed=0, keep=keep) == first
    assert obfuscate(source, PY, "L5", seed=1, keep=keep) != first
    with pytest.raises(ValueError):
        obfuscate(source, PY, "L6", seed=0)  # L6 needs a donor
    with pytest.raises(ValueError):
        obfuscate(source, PY, "L9", seed=0)


def test_renaming_reaches_f_string_holes() -> None:
    source = "def show(total):\n    label = 'x'\n    return f'{label}: {total:.2f}'\n"

    renamed = rename_identifiers(source, PY, random.Random(0), keep=frozenset({"show"}))

    namespace: dict[str, object] = {}
    exec(renamed, namespace)  # noqa: S102 - our own generated test code
    assert namespace["show"](2) == "x: 2.00"  # type: ignore[operator]
    assert "label" not in renamed and "total" not in renamed


def test_renaming_keeps_attributes_keyword_arguments_and_class_members() -> None:
    source = (
        "class Box:\n"
        "    size = 3\n"
        "    def grow(self, by):\n"
        "        self.size += by\n"
        "        return sorted([self.size], key=abs)\n"
        "def make(by):\n"
        "    box = Box()\n"
        "    return box.grow(by=by)\n"
    )

    renamed = rename_identifiers(source, PY, random.Random(0), keep=frozenset({"make"}))

    namespace: dict[str, object] = {}
    exec(renamed, namespace)  # noqa: S102 - our own generated test code
    assert namespace["make"](2) == [5]  # type: ignore[operator]
    assert "self.size" in renamed and "def grow" in renamed and "by=" in renamed


def test_for_loops_become_while_loops_only_when_safe() -> None:
    safe = "def f(n):\n    t = 0\n    for i in range(1, n):\n        t += i\n    return t\n"
    used_after = "def f(n):\n    for i in range(n):\n        pass\n    return i\n"
    with_continue = (
        "def f(n):\n    t = 0\n    for i in range(n):\n"
        "        if i % 2:\n            continue\n        t += i\n    return t\n"
    )

    converted = {_py_for_to_while(safe, random.Random(seed)) for seed in range(10)}

    assert any("while i < n:" in c for c in converted)
    for code in converted:
        namespace: dict[str, object] = {}
        exec(code, namespace)  # noqa: S102 - our own generated test code
        assert namespace["f"](5) == 10  # type: ignore[operator]
    for unsafe in (used_after, with_continue):
        assert all(_py_for_to_while(unsafe, random.Random(s)) == unsafe for s in range(10))
    cpp = (
        "int f(int n) { int t = 0;"
        " for (int i = 0; i < n; i++) { if (i % 2) continue; t += i; } return t; }"
    )
    assert all(_cpp_for_to_while(cpp, random.Random(s)) == cpp for s in range(10))
