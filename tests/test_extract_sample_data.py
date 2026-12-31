from __future__ import annotations

import zipfile

import pytest

from scripts import extract_sample_data


def test_sample_archive_extracts_to_the_documented_index_root(monkeypatch, tmp_path):
    archive_path = tmp_path / "nimbus_sample_data.zip"
    destination = tmp_path / "sample_data"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "nimbus_sample_data/drive_upload/Policies/Refund_Policy.txt",
            "Refunds are available within ten days.",
        )

    monkeypatch.setattr(extract_sample_data, "ARCHIVE", archive_path)
    monkeypatch.setattr(extract_sample_data, "DESTINATION", destination)

    extract_sample_data.main()

    expected = (
        destination
        / "nimbus_sample_data"
        / "drive_upload"
        / "Policies"
        / "Refund_Policy.txt"
    )
    assert expected.is_file()
    assert expected.read_text(encoding="utf-8").startswith("Refunds are available")
    assert not (destination / "nimbus_sample_data" / "nimbus_sample_data").exists()


def test_sample_archive_rejects_path_traversal(monkeypatch, tmp_path):
    archive_path = tmp_path / "malicious.zip"
    destination = tmp_path / "sample_data"
    outside = tmp_path / "outside.txt"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../outside.txt", "must not escape")

    monkeypatch.setattr(extract_sample_data, "ARCHIVE", archive_path)
    monkeypatch.setattr(extract_sample_data, "DESTINATION", destination)

    with pytest.raises(SystemExit, match="Unsafe archive path"):
        extract_sample_data.main()

    assert not outside.exists()
