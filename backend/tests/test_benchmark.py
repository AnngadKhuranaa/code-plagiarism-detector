"""The benchmark end to end on a small slice, with the fake embedder."""

import ast
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from core.config import REPO_ROOT, Settings
from eval.dataset import load_sample_tasks
from eval.obfuscate import LEVELS
from eval.run_benchmark import render_report, run_benchmark, update_config_defaults
from tests.fakes import FakeEmbedder


@pytest.fixture(scope="module")
def result():  # type: ignore[no-untyped-def]
    tasks = [
        replace(t, originals=dict(sorted(t.originals.items())[:4])) for t in load_sample_tasks()
    ]
    return run_benchmark(Settings(), FakeEmbedder(), variants_per_level=1, tasks=tasks)


def test_result_shape(result) -> None:  # type: ignore[no-untyped-def]
    assert result.dataset["submissions"] == 2 * 4 * (1 + len(LEVELS))
    assert result.dataset["positive_pairs"] == 2 * 4 * len(LEVELS)
    names = [m.name for m in result.methods]
    assert names == [
        "winnow",
        "ast",
        "embed",
        "configured fusion (logistic)",
        "fitted fusion (logistic)",
    ]
    for method in result.methods:
        assert 0 <= method.average_precision <= 1
        assert set(method.by_level) == set(LEVELS)
    assert 0 < result.threshold < 1
    assert set(result.fusion()) == {
        "method", "weight_winnow", "weight_ast", "weight_embed", "bias", "threshold",
        "target_precision",
    }  # fmt: skip
    assert set(result.samples) == {"python", "cpp"}
    assert result.samples["python"]["fitted"]["planted"] == 9


def test_easy_levels_are_found(result) -> None:  # type: ignore[no-untyped-def]
    fitted = result.methods[-1]
    assert fitted.by_level["L1"]["recall"] == 1.0
    assert fitted.by_level["L2"]["recall"] == 1.0


def test_report(result) -> None:  # type: ignore[no-untyped-def]
    report = render_report(result, Settings())

    assert report.startswith("# Detection benchmark")
    assert "| fitted fusion (logistic) |" in report
    assert "| Method | L1 | L2 | L3 | L4 | L5 | L6 |" in report


def test_update_config_defaults(tmp_path: Path, result) -> None:  # type: ignore[no-untyped-def]
    config = tmp_path / "config.py"
    env = tmp_path / ".env.example"
    shutil.copy(REPO_ROOT / "backend" / "core" / "config.py", config)
    shutil.copy(REPO_ROOT / ".env.example", env)
    fusion = result.fusion()

    update_config_defaults(fusion, config, env)

    text = config.read_text()
    ast.parse(text)  # still valid Python
    assert 'fusion_method: Literal["weighted_max", "logistic"] = "logistic"' in text
    assert f"fusion_weight_winnow: float = {fusion['weight_winnow']}" in text
    assert f"flag_threshold: float = Field({fusion['threshold']}," in text
    assert f"DOPPEL_FUSION_BIAS={fusion['bias']}" in env.read_text()
    assert "DOPPEL_FUSION_METHOD=logistic" in env.read_text()
