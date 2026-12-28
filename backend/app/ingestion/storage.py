import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

CONTENT_TYPE_SUFFIXES: dict[str, str] = {
    "text/html": ".html",
    "application/xhtml+xml": ".html",
    "application/pdf": ".pdf",
    "application/json": ".json",
    "text/plain": ".txt",
    "text/csv": ".csv",
    "application/xml": ".xml",
    "text/xml": ".xml",
}


@dataclass(frozen=True, slots=True)
class StoredObject:
    content_hash: str
    storage_path: str
    byte_size: int


class RawSnapshotStorage:
    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir.expanduser().resolve()

    @property
    def base_dir(self) -> Path:
        return self._base_dir

    def save(
        self,
        source_id: uuid.UUID,
        content: bytes,
        content_type: str | None = None,
    ) -> StoredObject:
        content_hash = hashlib.sha256(content).hexdigest()
        suffix = _suffix_for_content_type(content_type)
        relative_path = Path("sources") / str(source_id) / f"{content_hash}{suffix}"
        target = (self._base_dir / relative_path).resolve()
        if not target.is_relative_to(self._base_dir):
            raise ValueError("Resolved storage path escapes the storage directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != content:
            temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
            try:
                temporary.write_bytes(content)
                temporary.replace(target)
            finally:
                if temporary.exists():
                    temporary.unlink()
        return StoredObject(
            content_hash=content_hash,
            storage_path=relative_path.as_posix(),
            byte_size=len(content),
        )

    def read_bytes(self, storage_path: str) -> bytes:
        relative = Path(storage_path)
        if relative.is_absolute():
            raise ValueError("Storage path must be relative")
        target = (self._base_dir / relative).resolve()
        if not target.is_relative_to(self._base_dir):
            raise ValueError("Resolved storage path escapes the storage directory")
        return target.read_bytes()


def _suffix_for_content_type(content_type: str | None) -> str:
    if not content_type:
        return ".bin"
    media_type = content_type.split(";", 1)[0].strip().lower()
    return CONTENT_TYPE_SUFFIXES.get(media_type, ".bin")
