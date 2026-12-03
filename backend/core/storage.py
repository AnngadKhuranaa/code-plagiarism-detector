"""Private storage for uploaded archives. Azure Blob will implement the same interface."""

import os
import shutil
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import BinaryIO, Protocol

from core.config import get_settings


class Storage(Protocol):
    def save(self, key: str, data: BinaryIO) -> None: ...

    def local_path(self, key: str) -> AbstractContextManager[Path]:
        """A readable local copy of the object, valid inside the ``with`` block."""
        ...

    def delete(self, key: str) -> None: ...


class LocalStorage:
    """Files on local disk, for development."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _resolve(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise ValueError(f"Invalid storage key: {key!r}")
        return path

    def save(self, key: str, data: BinaryIO) -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        partial = path.with_name(path.name + ".part")
        data.seek(0)
        with open(partial, "wb", opener=lambda p, flags: os.open(p, flags, 0o600)) as out:
            shutil.copyfileobj(data, out)
        partial.replace(path)  # readers never see a half-written upload

    @contextmanager
    def local_path(self, key: str) -> Iterator[Path]:
        path = self._resolve(key)
        if not path.is_file():
            raise FileNotFoundError(f"No stored object: {key!r}")
        yield path

    def delete(self, key: str) -> None:
        self._resolve(key).unlink(missing_ok=True)


def get_storage() -> Storage:
    settings = get_settings()
    if settings.storage_backend == "local":
        return LocalStorage(settings.upload_dir)
    raise NotImplementedError("Azure Blob storage is not implemented yet")
