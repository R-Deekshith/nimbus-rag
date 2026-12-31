from dataclasses import replace

import pytest

from config.settings import Settings


def test_loopback_binding_does_not_require_an_api_key():
    Settings().validate()
    replace(Settings(), app_host="::1").validate()


def test_non_loopback_binding_requires_a_long_api_key():
    with pytest.raises(ValueError, match="at least 32 characters"):
        replace(Settings(), app_host="0.0.0.0").validate()
    with pytest.raises(ValueError, match="at least 32 characters"):
        replace(Settings(), app_host="192.0.2.10", app_api_key="too-short").validate()
    replace(Settings(), app_host="0.0.0.0", app_api_key="a" * 32).validate()


def test_cors_wildcards_and_non_origin_urls_are_rejected():
    with pytest.raises(ValueError, match="wildcards are not allowed"):
        replace(Settings(), cors_allowed_origins=("*",)).validate()
    with pytest.raises(ValueError, match="CORS_ALLOWED_ORIGINS"):
        replace(Settings(), cors_allowed_origins=("https://example.com/path",)).validate()
    with pytest.raises(ValueError, match="CORS_ALLOWED_ORIGINS"):
        replace(Settings(), cors_allowed_origins=("file:///tmp",)).validate()


def test_explicit_https_cors_origin_is_accepted():
    replace(Settings(), cors_allowed_origins=("https://app.example.com",)).validate()


def test_runtime_ocr_does_not_use_pillow_pytesseract_or_imagemath():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    runtime_dirs = ("api", "config", "connectors", "database", "embedding", "llm", "processing", "search", "services")
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for directory in runtime_dirs
        for path in (root / directory).rglob("*.py")
    )
    assert "PIL" not in source
    assert "pytesseract" not in source
    assert "ImageMath" not in source
    assert "import subprocess" not in source

    manifests = (
        "requirements.txt",
        "requirements-prod.in",
        "requirements-lock.txt",
        "requirements-prod-lock.txt",
    )
    for manifest in manifests:
        requirements = (root / manifest).read_text(encoding="utf-8").lower()
        assert "pillow" not in requirements, manifest
        assert "pytesseract" not in requirements, manifest
