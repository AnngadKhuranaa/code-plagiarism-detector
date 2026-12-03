"""Submission discovery from the folder layouts instructors actually upload."""

from pathlib import Path

import pytest

from core.config import Settings
from detection.extract import ExtractResult, extract_submissions
from jobs.pipeline import extract_limits
from tests.conftest import ZipBuilder

CPP = Settings().cpp_extensions


def extract(tmp_path: Path, data: bytes) -> ExtractResult:
    path = tmp_path / "upload.zip"
    path.write_bytes(data)
    return extract_submissions(path, CPP, extract_limits(Settings()))


def layout(result: ExtractResult) -> dict[str, list[str]]:
    return {s.student_key: [f.path for f in s.files] for s in result.submissions}


def test_one_folder_per_student(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip(
        {
            "alice/main.cpp": "int main() {}",
            "alice/src/util.h": "int f();",
            "bob/main.cpp": "int main() {}",
            "README.md": "instructions",
        }
    )

    assert layout(extract(tmp_path, data)) == {
        "alice": ["main.cpp", "src/util.h"],
        "bob": ["main.cpp"],
    }


def test_one_file_per_student(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip({"alice.cpp": "int a;", "bob.CPP": "int b;", "carol.py": "x = 1"})

    result = extract(tmp_path, data)

    assert layout(result) == {"alice": ["alice.cpp"], "bob": ["bob.CPP"]}
    assert [s.path for s in result.skipped] == ["carol.py"]


def test_wrapper_folders_are_stripped(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip(
        {
            "lab1/submissions/alice/main.cpp": "int a;",
            "lab1/submissions/bob/main.cpp": "int b;",
            "__MACOSX/lab1/._x": "junk",
            "notes.txt": "outside the wrapper",
        }
    )

    assert layout(extract(tmp_path, data)) == {"alice": ["main.cpp"], "bob": ["main.cpp"]}


@pytest.mark.parametrize("root", ["", "lab1/"])
def test_lone_source_folder_is_still_a_student(
    tmp_path: Path, make_zip: ZipBuilder, root: str
) -> None:
    data = make_zip(
        {
            f"{root}alice/main.cpp": "int a;",
            f"{root}alice/util.cpp": "int b;",
            f"{root}bob/report.pdf": "%PDF",
        }
    )

    assert layout(extract(tmp_path, data)) == {"alice": ["main.cpp", "util.cpp"]}


def test_wrapped_flat_files(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip({"lab1/alice.cpp": "int a;", "lab1/bob.cpp": "int b;"})

    assert list(layout(extract(tmp_path, data))) == ["alice", "bob"]


def test_mixed_layout_and_clashing_names(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip(
        {
            "alice/main.cpp": "int a;",
            "alice.cpp": "int b;",
            "bob.cpp": "int c;",
            "bob.h": "int d;",
        }
    )

    assert list(layout(extract(tmp_path, data))) == ["alice", "alice.cpp", "bob.cpp", "bob.h"]


def test_content_decoding_and_metrics(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip(
        {
            "a.cpp": "int a;\r\n\r\nint b;\r\n",
            "b.cpp": "int a;\n\nint b;\n",
            "c.cpp": "// caf\xe9".encode("latin-1"),
            "d.cpp": "int w;".encode("utf-16"),
        }
    )

    a, b, c, d = extract(tmp_path, data).submissions

    assert a.loc == 2
    assert a.content_hash == b.content_hash != c.content_hash
    assert c.files[0].content == "// caf\xe9"
    assert d.files[0].content == "int w;"


def test_no_source_files(tmp_path: Path, make_zip: ZipBuilder) -> None:
    result = extract(tmp_path, make_zip({"alice/essay.docx": "text"}))

    assert result.submissions == ()
    assert len(result.skipped) == 1
