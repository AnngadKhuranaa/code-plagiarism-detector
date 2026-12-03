"""Build the upload zips from samples/<language>/submissions.

Run from anywhere: python samples/make_zips.py. Entries are sorted and use a fixed
timestamp, so the zips only change when a submission changes.
"""

import json
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def _is_junk(path: Path, root: Path) -> bool:
    """Caches and hidden files that a local run of the code may leave behind."""
    return any(part == "__pycache__" or part.startswith(".") for part in path.relative_to(root).parts)


def build(language: str, zip_name: str) -> Path:
    source = HERE / language / "submissions"
    target = HERE / zip_name
    wrapper = Path(zip_name).stem  # e.g. "python_lab3/alice/marks.py", like a real export
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        files = (p for p in source.rglob("*") if p.is_file() and not _is_junk(p, source))
        for path in sorted(files):
            info = zipfile.ZipInfo(f"{wrapper}/{path.relative_to(source).as_posix()}", FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    return target


if __name__ == "__main__":
    truth = json.loads((HERE / "ground_truth.json").read_text())
    for language, spec in truth.items():
        print(build(language, spec["zip"]).relative_to(HERE.parent))
