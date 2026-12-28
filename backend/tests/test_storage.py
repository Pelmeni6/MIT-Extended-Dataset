import hashlib
import uuid
from pathlib import Path

import pytest

from app.ingestion.storage import RawSnapshotStorage


def test_raw_snapshot_storage_saves_content_with_hash_and_relative_path(
    tmp_path: Path,
) -> None:
    storage = RawSnapshotStorage(tmp_path / "raw_documents")
    source_id = uuid.uuid4()
    content = b"SYNTHETIC TEST SNAPSHOT CONTENT"

    stored = storage.save(source_id, content, "text/html; charset=utf-8")

    assert stored.content_hash == hashlib.sha256(content).hexdigest()
    assert stored.byte_size == len(content)
    assert stored.storage_path == f"sources/{source_id}/{stored.content_hash}.html"
    assert not Path(stored.storage_path).is_absolute()
    assert storage.read_bytes(stored.storage_path) == content
    assert storage.base_dir.joinpath(stored.storage_path).read_bytes() == content


def test_raw_snapshot_storage_uses_bin_suffix_for_unknown_content_type(
    tmp_path: Path,
) -> None:
    storage = RawSnapshotStorage(tmp_path)
    source_id = uuid.uuid4()
    content = b"%PDF-1.7 synthetic test bytes"

    stored = storage.save(source_id, content, "application/octet-stream")

    assert stored.storage_path.endswith(".bin")
    assert storage.read_bytes(stored.storage_path) == content


def test_raw_snapshot_storage_rejects_path_traversal(tmp_path: Path) -> None:
    storage = RawSnapshotStorage(tmp_path)

    with pytest.raises(ValueError):
        storage.read_bytes("../outside.txt")
    with pytest.raises(ValueError):
        storage.read_bytes(str(tmp_path / "absolute.txt"))


def test_raw_snapshot_storage_is_idempotent_for_same_content(tmp_path: Path) -> None:
    storage = RawSnapshotStorage(tmp_path)
    source_id = uuid.uuid4()
    content = b"SYNTHETIC TEST CONTENT"

    first = storage.save(source_id, content, "text/plain")
    second = storage.save(source_id, content, "text/plain")

    assert first == second
    assert storage.read_bytes(first.storage_path) == content
