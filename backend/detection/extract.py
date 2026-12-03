"""Pipeline stage 1 (SPEC 7.1): safe unzip and submission discovery.

The archive is hostile input. Nothing is ever written to disk: accepted source
files are decompressed into memory, within the given limits, and returned. Entries
that only a malicious archive would contain reject the whole upload; entries that
are merely irrelevant are skipped and reported.
"""

import codecs
import hashlib
import re
import stat
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

_READ_CHUNK = 64 * 1024
_ARCHIVE_SUFFIXES = frozenset({".zip", ".jar", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"})
_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


class ArchiveRejected(Exception):
    """The upload as a whole is unsafe or unusable. The message is safe to show users."""


@dataclass(frozen=True)
class ExtractLimits:
    max_zip_bytes: int
    max_files: int
    max_file_bytes: int
    max_uncompressed_bytes: int
    max_compression_ratio: float
    compression_ratio_min_bytes: int
    max_path_chars: int
    ignored_dir_names: tuple[str, ...]


@dataclass(frozen=True)
class SourceFile:
    path: str  # relative to the submission root, "/" separated
    content: str


@dataclass(frozen=True)
class DiscoveredSubmission:
    student_key: str
    files: tuple[SourceFile, ...]

    @property
    def loc(self) -> int:
        """Non-blank lines across all files."""
        return sum(1 for f in self.files for line in f.content.split("\n") if line.strip())

    @property
    def content_hash(self) -> str:
        """Depends on file contents only, so renaming files does not change it."""
        digests = sorted(hashlib.sha256(f.content.encode()).hexdigest() for f in self.files)
        return hashlib.sha256("".join(digests).encode()).hexdigest()


@dataclass(frozen=True)
class SkippedFile:
    path: str
    reason: str


@dataclass(frozen=True)
class ExtractResult:
    submissions: tuple[DiscoveredSubmission, ...]
    skipped: tuple[SkippedFile, ...]


def _printable(name: str, limits: ExtractLimits) -> str:
    return _CONTROL_CHARS.sub("?", name)[: limits.max_path_chars]


def _safe_parts(info: zipfile.ZipInfo, limits: ExtractLimits) -> tuple[str, ...]:
    """Split an entry name into components, rejecting anything that could escape a root."""
    raw = info.orig_filename
    shown = _printable(raw, limits)
    if "\x00" in raw:
        raise ArchiveRejected(f"Entry name contains a null byte: {shown}")
    name = raw.replace("\\", "/")
    if name.startswith("/") or _DRIVE_PREFIX.match(name):
        raise ArchiveRejected(f"Entry has an absolute path: {shown}")
    parts = tuple(part for part in name.split("/") if part not in ("", "."))
    if ".." in parts:
        raise ArchiveRejected(f"Entry attempts path traversal: {shown}")
    return parts


def _check_file_type(info: zipfile.ZipInfo, limits: ExtractLimits) -> None:
    kind = stat.S_IFMT(info.external_attr >> 16)  # Unix mode; 0 when not recorded
    shown = _printable(info.orig_filename, limits)
    if kind == stat.S_IFLNK:
        raise ArchiveRejected(f"Archive contains a symbolic link: {shown}")
    if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise ArchiveRejected(f"Archive contains a special file: {shown}")


def _check_declared_sizes(entries: list[zipfile.ZipInfo], limits: ExtractLimits) -> None:
    """Zip-bomb checks on the central directory, before anything is decompressed."""
    if len(entries) > limits.max_files:
        raise ArchiveRejected(f"Archive has more than {limits.max_files} files")

    def too_dense(size: int, compressed: int) -> bool:
        return (
            size > limits.compression_ratio_min_bytes
            and size > limits.max_compression_ratio * max(compressed, 1)
        )

    for info in entries:
        if too_dense(info.file_size, info.compress_size):
            raise ArchiveRejected(
                "Suspicious compression ratio (possible zip bomb): "
                + _printable(info.orig_filename, limits)
            )
    total = sum(info.file_size for info in entries)
    if total > limits.max_uncompressed_bytes:
        raise ArchiveRejected(f"Archive expands to more than {limits.max_uncompressed_bytes} bytes")
    if too_dense(total, sum(info.compress_size for info in entries)):
        raise ArchiveRejected("Suspicious overall compression ratio (possible zip bomb)")


def _is_clutter(parts: tuple[str, ...], limits: ExtractLimits) -> bool:
    """Files the student did not write: hidden, system or installed dependencies."""
    return any(p.startswith(".") for p in parts) or any(
        p in limits.ignored_dir_names for p in parts[:-1]
    )


def _skip_reason(
    info: zipfile.ZipInfo,
    parts: tuple[str, ...],
    extensions: frozenset[str],
    limits: ExtractLimits,
) -> str | None:
    """Why an entry is not analysed, judged from metadata alone."""
    if _is_clutter(parts, limits):
        return "hidden, system or dependency file"
    joined = "/".join(parts)
    if len(joined) > limits.max_path_chars:
        return "path too long"
    if _CONTROL_CHARS.search(joined):
        return "control characters in name"
    suffix = PurePosixPath(parts[-1]).suffix.lower()
    if suffix in _ARCHIVE_SUFFIXES:
        return "nested archive (not unpacked)"
    if suffix not in extensions:
        return "not a source file for this language"
    if info.flag_bits & 0x1:
        return "encrypted"
    if info.file_size > limits.max_file_bytes:
        return f"larger than {limits.max_file_bytes} bytes"
    return None


def _read_entry(archive: zipfile.ZipFile, info: zipfile.ZipInfo, budget: int) -> bytes:
    """Decompress one entry, never trusting the declared size to bound the output."""
    chunks: list[bytes] = []
    size = 0
    with archive.open(info) as stream:
        while chunk := stream.read(_READ_CHUNK):
            size += len(chunk)
            if size > budget:
                raise ArchiveRejected("Archive expands beyond its size limits")
            chunks.append(chunk)
    return b"".join(chunks)


def _decode(data: bytes) -> str | None:
    """Return text with "\\n" line endings, or None if the data looks binary."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        try:
            text = data.decode("utf-16")
        except UnicodeDecodeError:
            return None
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
    if "\x00" in text:
        return None
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _read_sources(
    archive: zipfile.ZipFile, extensions: frozenset[str], limits: ExtractLimits
) -> tuple[dict[tuple[str, ...], str], list[tuple[str, ...]], list[SkippedFile]]:
    """Accepted sources, the paths of the student's other files, and the skip report."""
    entries = [i for i in archive.infolist() if not i.filename.replace("\\", "/").endswith("/")]
    # Every entry is vetted, including directories and files we would skip anyway.
    for info in archive.infolist():
        _safe_parts(info, limits)
        _check_file_type(info, limits)
    _check_declared_sizes(entries, limits)

    sources: dict[tuple[str, ...], str] = {}
    others: list[tuple[str, ...]] = []
    skipped: list[SkippedFile] = []
    remaining = limits.max_uncompressed_bytes
    for info in entries:
        parts = _safe_parts(info, limits)
        if not parts:
            continue
        shown = _printable("/".join(parts), limits)
        reason = _skip_reason(info, parts, extensions, limits)
        if reason is None and parts in sources:
            reason = "duplicate path"
        if reason is None:
            data = _read_entry(archive, info, min(limits.max_file_bytes, remaining))
            remaining -= len(data)
            text = _decode(data)
            if text is None:
                reason = "binary content"
            elif not text.strip():
                reason = "empty file"
            else:
                sources[parts] = text
        if reason is not None:
            skipped.append(SkippedFile(shown, reason))
            if not _is_clutter(parts, limits):
                others.append(parts)
    return sources, others, skipped


def discover_submissions(
    sources: dict[tuple[str, ...], str],
    other_paths: Iterable[tuple[str, ...]] = (),
) -> tuple[DiscoveredSubmission, ...]:
    """Group files into submissions: one per top-level folder, or one per loose file.

    Wrapper folders (the whole upload zipped as "lab1/...") are stripped first: while
    all sources and every other folder sit under the same single folder, that folder
    cannot be a student, because a batch with one student has nothing to compare.
    ``other_paths`` are the non-source files: a classmate who uploaded only a PDF
    still proves that the folders at this level are students.
    """
    files = dict(sources)
    others = {p for p in other_paths if len(p) > 1}  # loose non-sources decide nothing
    while files and all(len(p) > 1 for p in files) and len({p[0] for p in {*files, *others}}) == 1:
        files = {parts[1:]: text for parts, text in files.items()}
        others = {parts[1:] for parts in others if len(parts) > 2}

    folders: dict[str, list[SourceFile]] = {}
    loose: list[SourceFile] = []
    for parts, text in sorted(files.items()):
        if len(parts) == 1:
            loose.append(SourceFile(parts[0], text))
        else:
            folders.setdefault(parts[0], []).append(SourceFile("/".join(parts[1:]), text))

    grouped = {key: tuple(members) for key, members in folders.items()}
    stems = Counter(PurePosixPath(f.path).stem for f in loose)
    for file in loose:
        stem = PurePosixPath(file.path).stem
        key = file.path if stems[stem] > 1 or stem in folders else stem
        while key in grouped:
            key += " (file)"
        grouped[key] = (file,)
    return tuple(DiscoveredSubmission(key, grouped[key]) for key in sorted(grouped))


def extract_submissions(
    zip_path: Path, extensions: tuple[str, ...], limits: ExtractLimits
) -> ExtractResult:
    """Safely read an uploaded zip. Raises ArchiveRejected for unsafe or corrupt input."""
    if zip_path.stat().st_size > limits.max_zip_bytes:
        raise ArchiveRejected(f"Archive is larger than {limits.max_zip_bytes} bytes")
    allowed = frozenset(e.lower() for e in extensions)
    try:
        with zipfile.ZipFile(zip_path) as archive:
            sources, others, skipped = _read_sources(archive, allowed, limits)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, ValueError) as exc:
        raise ArchiveRejected("Not a valid, supported zip archive") from exc
    return ExtractResult(discover_submissions(sources, others), tuple(skipped))
