"""Malicious and broken archives."""

import stat
import struct
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from core.config import Settings
from detection.extract import ArchiveRejected, ExtractResult, extract_submissions
from jobs.pipeline import extract_limits
from tests.conftest import ZipBuilder

LIMITS = extract_limits(Settings())
PY = (".py",)


def extract(tmp_path: Path, data: bytes, **overrides: Any) -> ExtractResult:
    path = tmp_path / "upload.zip"
    path.write_bytes(data)
    return extract_submissions(path, PY, replace(LIMITS, **overrides))


def zip_with_entry(info: ZipInfo, content: bytes) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr(info, content)
    return buffer.getvalue()


@pytest.mark.parametrize(
    "name",
    [
        "../evil.py",
        "alice/../../evil.py",
        "alice\\..\\..\\evil.py",
        "/etc/evil.py",
        "\\\\server\\share\\evil.py",
        "C:\\evil.py",
        "../notes.txt",  # rejected even though the file type would be skipped
        "../../",
    ],
)
def test_path_traversal_rejected(tmp_path: Path, make_zip: ZipBuilder, name: str) -> None:
    data = make_zip({"bob/ok.py": "x = 1", name: "x = 2"})

    with pytest.raises(ArchiveRejected, match="traversal|absolute"):
        extract(tmp_path, data)


@pytest.mark.parametrize(
    ("kind", "message"), [(stat.S_IFLNK, "symbolic link"), (stat.S_IFIFO, "special file")]
)
def test_links_and_special_files_rejected(tmp_path: Path, kind: int, message: str) -> None:
    info = ZipInfo("alice/link.py")
    info.create_system = 3  # Unix
    info.external_attr = (kind | 0o777) << 16

    with pytest.raises(ArchiveRejected, match=message):
        extract(tmp_path, zip_with_entry(info, b"/etc/passwd"))


def test_high_compression_ratio_rejected(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip({"alice/bomb.py": b"a" * (5 * 1024 * 1024)})

    with pytest.raises(ArchiveRejected, match="zip bomb"):
        extract(tmp_path, data)


def test_many_small_dense_files_rejected(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip({f"s{i}/a.py": b"a" * 900_000 for i in range(4)})

    with pytest.raises(ArchiveRejected, match="overall compression ratio"):
        extract(tmp_path, data)


def test_total_uncompressed_size_limit(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip({"a/a.py": "x = 1\n" * 100, "b/b.py": "y = 2\n" * 100})

    with pytest.raises(ArchiveRejected, match="expands to more than"):
        extract(tmp_path, data, max_uncompressed_bytes=1000)


def test_forged_size_header_rejected(tmp_path: Path) -> None:
    """The directory claims 10 bytes; the entry really inflates to 100 000."""
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("alice/a.py", b"a" * 100_000)
    data = bytearray(buffer.getvalue())
    central = data.index(b"PK\x01\x02")
    struct.pack_into("<I", data, central + 24, 10)  # uncompressed size

    with pytest.raises(ArchiveRejected):
        extract(tmp_path, bytes(data))


def test_file_count_limit(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip({f"s{i}.py": "x = 1" for i in range(4)})

    with pytest.raises(ArchiveRejected, match="more than 3 files"):
        extract(tmp_path, data, max_files=3)


def test_archive_size_limit(tmp_path: Path, make_zip: ZipBuilder) -> None:
    with pytest.raises(ArchiveRejected, match="larger than"):
        extract(tmp_path, make_zip({"a.py": "x = 1"}), max_zip_bytes=10)


@pytest.mark.parametrize("data", [b"", b"not a zip at all", b"PK\x03\x04 truncated"])
def test_corrupt_archive_rejected(tmp_path: Path, data: bytes) -> None:
    with pytest.raises(ArchiveRejected, match="Not a valid"):
        extract(tmp_path, data)


def test_corrupt_entry_rejected(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = bytearray(make_zip({"alice/a.py": "print('hello world')\n" * 20}))
    data[45] ^= 0xFF  # inside the compressed stream

    with pytest.raises(ArchiveRejected):
        extract(tmp_path, bytes(data))


def test_irrelevant_files_skipped_and_reported(tmp_path: Path, make_zip: ZipBuilder) -> None:
    data = make_zip(
        {
            "alice/main.py": "print(1)",
            "bob/main.py": "print(2)",
            "alice/report.pdf": "%PDF",
            "alice/.git/hooks/x.py": "print(3)",
            "__MACOSX/alice/._main.py": "junk",
            "alice/venv/lib.py": "print(4)",
            "alice/old.zip": "PK",
            "alice/blob.py": b"\x00\x01\x02",
            "alice/empty.py": "  \n",
            "alice/huge.py": "x = 1\n" * 100,
        }
    )

    result = extract(tmp_path, data, max_file_bytes=200)

    assert [s.student_key for s in result.submissions] == ["alice", "bob"]
    assert [f.path for f in result.submissions[0].files] == ["main.py"]
    reasons = {s.path: s.reason for s in result.skipped}
    assert reasons == {
        "alice/report.pdf": "not a source file for this language",
        "alice/.git/hooks/x.py": "hidden, system or dependency file",
        "__MACOSX/alice/._main.py": "hidden, system or dependency file",
        "alice/venv/lib.py": "hidden, system or dependency file",
        "alice/old.zip": "nested archive (not unpacked)",
        "alice/blob.py": "binary content",
        "alice/empty.py": "empty file",
        "alice/huge.py": "larger than 200 bytes",
    }
