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
