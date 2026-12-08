from detection.normalize import SourceLanguage
from eval.dataset import BenchSubmission, labelled_pairs, load_sample_tasks


def sub(key: str, family: str, level: str = "L0", donor: str | None = None) -> BenchSubmission:
    return BenchSubmission(key, "t", SourceLanguage.PYTHON, family, level, "a.py", "", donor)


def test_pair_labels() -> None:
    suite = [
        sub("a", "a"),
        sub("b", "b"),
        sub("c", "c"),
        sub("a_L2", "a", "L2"),
        sub("a_L4", "a", "L4"),
        sub("a_L6", "a", "L6", donor="b"),
    ]

    labels = {
        tuple(sorted((p.a.key, p.b.key))): (p.positive, p.level) for p in labelled_pairs(suite)
    }

    assert labels[("a", "a_L2")] == (True, "L2")
    assert labels[("a", "a_L6")] == (True, "L6")
    assert labels[("a", "b")] == (False, None)
    assert labels[("a_L2", "c")] == (False, None)
    assert ("a_L2", "a_L4") not in labels  # two variants of one original
    assert ("a_L6", "b") not in labels  # the L6 variant contains b's code
    assert labels[("a_L6", "c")] == (False, None)


def test_originals_exclude_the_planted_copies() -> None:
    tasks = {t.name: t for t in load_sample_tasks()}

    assert len(tasks["python"].originals) == 13
    assert len(tasks["cpp"].originals) == 12
    assert "nadia" not in tasks["python"].originals  # a planted copy of aisha
    assert "aisha" in tasks["python"].originals
