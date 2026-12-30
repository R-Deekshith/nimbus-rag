from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "sample_data" / "nimbus_sample_data.zip"
DESTINATION = ROOT / "sample_data" / "nimbus_sample_data"


def main() -> None:
    if not ARCHIVE.exists():
        raise SystemExit(f"Missing sample archive: {ARCHIVE}")
    DESTINATION.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"ZIP integrity check failed at {bad}")
        for member in archive.infolist():
            target = (DESTINATION / member.filename).resolve()
            if DESTINATION.resolve() not in target.parents and target != DESTINATION.resolve():
                raise SystemExit(f"Unsafe archive path: {member.filename}")
        archive.extractall(DESTINATION)
    print(f"Extracted Nimbus sample dataset to {DESTINATION}")


if __name__ == "__main__":
    main()
