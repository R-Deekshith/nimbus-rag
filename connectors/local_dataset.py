from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Iterable

from models import DriveFile


class LocalDatasetConnector:
    """Offline fixture connector for exercising the same sync pipeline without Drive.

    This connector is explicitly a test/local-data source and never represents live Drive access.
    """

    def __init__(self, root: Path):
        self.root = Path(root).expanduser().resolve()
        self.source_name = "local_sample_data"
        if not self.root.exists() or not self.root.is_dir():
            raise FileNotFoundError(f"Local dataset directory does not exist: {self.root}")

    def list_files(self, root_folder_id: str | None = None) -> list[DriveFile]:
        files: list[DriveFile] = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(self.root)
            if any(part.startswith(".") for part in relative.parts):
                continue
            data = path.read_bytes()
            mime_type, _ = mimetypes.guess_type(path.name)
            if path.suffix.lower() == ".docx":
                mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            elif path.suffix.lower() == ".md":
                mime_type = "text/markdown"
            elif path.suffix.lower() == ".txt":
                mime_type = "text/plain"
            file_id = hashlib.sha256(relative.as_posix().encode("utf-8")).hexdigest()[:32]
            files.append(DriveFile(
                file_id=file_id,
                name=path.name,
                mime_type=mime_type or "application/octet-stream",
                modified_time=str(path.stat().st_mtime_ns),
                checksum_hint=hashlib.sha256(data).hexdigest(),
                folder_path=relative.parent.as_posix() if relative.parent.as_posix() != "." else "",
                web_view_link=None,
                raw_metadata={"local_path": str(path), "relative_path": relative.as_posix()},
            ))
        return files

    def download_file(self, file: DriveFile) -> bytes:
        raw_path = file.raw_metadata.get("local_path")
        path = Path(raw_path).resolve() if raw_path else None
        if path is None or self.root not in path.parents:
            raise PermissionError("Local dataset connector refused a path outside its configured root.")
        return path.read_bytes()
