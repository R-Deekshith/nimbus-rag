from __future__ import annotations

import sys
import types

import pytest

from config.settings import Settings
from connectors.google_drive import (
    GOOGLE_DOC_MIME,
    GOOGLE_FOLDER_MIME,
    GoogleDriveConnector,
)
from models import (
    DocumentProcessingError,
    DriveAuthError,
    DriveFile,
    DrivePermissionError,
)


class Request:
    def __init__(self, value):
        self.value = value
    def execute(self):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value


class FakeDriveFiles:
    def __init__(self):
        self.calls = []
        self.list_pages = {
            ("root", None): {"files": [
                {"id": "folder-a", "name": "Policies", "mimeType": GOOGLE_FOLDER_MIME},
                {"id": "pdf-1", "name": "one.pdf", "mimeType": "application/pdf", "modifiedTime": "2026-01-01"},
            ], "nextPageToken": "page-2"},
            ("root", "page-2"): {"files": [
                {"id": "txt-2", "name": "two.txt", "mimeType": "text/plain", "modifiedTime": "2026-01-02"}
            ]},
            ("folder-a", None): {"files": [
                {"id": "doc-3", "name": "policy", "mimeType": GOOGLE_DOC_MIME, "modifiedTime": "2026-01-03"}
            ]},
        }
        self.error = None
    def list(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            return Request(self.error)
        parent = kwargs["q"].split("'")[1]
        page = kwargs.get("pageToken")
        return Request(self.list_pages.get((parent, page), {"files": []}))
    def get_media(self, fileId, **kwargs):
        self.calls.append({"get_media": fileId})
        return Request(b"pdf-or-text-bytes")
    def export_media(self, fileId, mimeType):
        self.calls.append({"export_media": fileId, "mimeType": mimeType})
        return Request(b"native google doc export")


class FakeService:
    def __init__(self):
        self.files_api = FakeDriveFiles()
    def files(self):
        return self.files_api


def test_recursive_listing_and_pagination():
    settings = Settings.from_env()
    service = FakeService()
    connector = GoogleDriveConnector(settings, service=service)
    files = connector.list_files("root")
    assert {item.file_id for item in files} == {"pdf-1", "txt-2", "doc-3"}
    nested = next(item for item in files if item.file_id == "doc-3")
    assert nested.folder_path == "Policies"
    assert any(call.get("pageToken") == "page-2" for call in service.files_api.calls)


def test_drive_native_doc_export_uses_text_plain(monkeypatch):
    settings = Settings.from_env()
    service = FakeService()
    connector = GoogleDriveConnector(settings, service=service)

    class FakeDownloader:
        def __init__(self, buffer, request, chunksize):
            self.buffer, self.request = buffer, request
        def next_chunk(self):
            self.buffer.write(self.request.execute())
            return None, True

    googleapiclient = types.ModuleType("googleapiclient")
    googleapiclient.__path__ = []
    http_module = types.ModuleType("googleapiclient.http")
    http_module.MediaIoBaseDownload = FakeDownloader
    monkeypatch.setitem(sys.modules, "googleapiclient", googleapiclient)
    monkeypatch.setitem(sys.modules, "googleapiclient.http", http_module)

    native = DriveFile("doc-3", "policy", GOOGLE_DOC_MIME)
    assert connector.download_file(native) == b"native google doc export"
    assert service.files_api.calls[-1] == {"export_media": "doc-3", "mimeType": "text/plain"}


def test_oversized_pdf_metadata_is_rejected_before_drive_download():
    from dataclasses import replace

    settings = replace(Settings.from_env(), pdf_max_bytes=10)
    service = FakeService()
    connector = GoogleDriveConnector(settings, service=service)
    oversized = DriveFile(
        "large-pdf", "large.pdf", "application/pdf", raw_metadata={"size": "11"}
    )
    with pytest.raises(DocumentProcessingError, match="download was skipped"):
        connector.download_file(oversized)
    assert not any("get_media" in call for call in service.files_api.calls)


def test_oversized_pdf_without_size_metadata_stops_after_bounded_chunk(monkeypatch):
    from dataclasses import replace

    settings = replace(Settings.from_env(), pdf_max_bytes=10)
    service = FakeService()
    connector = GoogleDriveConnector(settings, service=service)

    class FakeDownloader:
        def __init__(self, buffer, request, chunksize):
            self.buffer, self.request, self.chunksize = buffer, request, chunksize
        def next_chunk(self):
            self.buffer.write(self.request.execute())
            return None, True

    googleapiclient = types.ModuleType("googleapiclient")
    googleapiclient.__path__ = []
    http_module = types.ModuleType("googleapiclient.http")
    http_module.MediaIoBaseDownload = FakeDownloader
    monkeypatch.setitem(sys.modules, "googleapiclient", googleapiclient)
    monkeypatch.setitem(sys.modules, "googleapiclient.http", http_module)

    oversized = DriveFile("unknown-size", "unknown.pdf", "application/pdf")
    with pytest.raises(DocumentProcessingError, match="download was stopped"):
        connector.download_file(oversized)


def test_drive_permission_errors_are_not_silently_ignored():
    settings = Settings.from_env()
    service = FakeService()
    error = RuntimeError("forbidden")
    error.resp = types.SimpleNamespace(status=403)
    service.files_api.error = error
    connector = GoogleDriveConnector(settings, service=service)
    with pytest.raises(DrivePermissionError):
        connector.list_files("root")


def test_missing_google_dependencies_are_reported_as_auth_setup_error(monkeypatch):
    import builtins

    settings = Settings.from_env()
    connector = GoogleDriveConnector(settings)
    original_import = builtins.__import__

    def import_without_google(name, *args, **kwargs):
        if name.startswith(("google", "googleapiclient")):
            raise ImportError("Google client dependencies intentionally unavailable in this test")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", import_without_google)
    with pytest.raises(DriveAuthError, match="Google Drive client libraries are missing"):
        connector._get_service()


def test_service_account_credentials_are_refreshed_before_drive_client_build(monkeypatch, tmp_path):
    """Service-account credentials must obtain a token before Drive discovery calls."""
    from dataclasses import replace

    refresh_calls = []
    build_calls = []

    class FakeAuthRequest:
        pass

    class FakeCredentials:
        def __init__(self):
            self.valid = False
            self.expired = True

        @classmethod
        def from_service_account_file(cls, filename, scopes):
            assert filename.endswith("service-account.json")
            assert scopes == ["https://www.googleapis.com/auth/drive.readonly"]
            return cls()

        def refresh(self, request):
            assert isinstance(request, FakeAuthRequest)
            refresh_calls.append(request)
            self.valid = True

        def has_scopes(self, scopes):
            return scopes == ["https://www.googleapis.com/auth/drive.readonly"]

    class FakeServiceAccountCredentials:
        from_service_account_file = FakeCredentials.from_service_account_file

    class FakeBuiltService:
        pass

    def fake_build(api, version, **kwargs):
        build_calls.append((api, version, kwargs))
        return FakeBuiltService()

    # Install a minimal fake Google package tree so the real connector auth path runs.
    google = types.ModuleType("google")
    google.__path__ = []
    google_auth = types.ModuleType("google.auth")
    google_auth.__path__ = []
    google_auth_transport = types.ModuleType("google.auth.transport")
    google_auth_transport.__path__ = []
    google_auth_requests = types.ModuleType("google.auth.transport.requests")
    google_auth_requests.Request = FakeAuthRequest
    google_oauth2 = types.ModuleType("google.oauth2")
    google_oauth2.__path__ = []
    google_oauth2_credentials = types.ModuleType("google.oauth2.credentials")
    google_oauth2_credentials.Credentials = FakeCredentials
    google_oauth2_service_account = types.ModuleType("google.oauth2.service_account")
    google_oauth2_service_account.Credentials = FakeServiceAccountCredentials
    google_oauth2.service_account = google_oauth2_service_account
    googleapiclient = types.ModuleType("googleapiclient")
    googleapiclient.__path__ = []
    googleapiclient_discovery = types.ModuleType("googleapiclient.discovery")
    googleapiclient_discovery.build = fake_build

    for name, module in {
        "google": google,
        "google.auth": google_auth,
        "google.auth.transport": google_auth_transport,
        "google.auth.transport.requests": google_auth_requests,
        "google.oauth2": google_oauth2,
        "google.oauth2.credentials": google_oauth2_credentials,
        "google.oauth2.service_account": google_oauth2_service_account,
        "googleapiclient": googleapiclient,
        "googleapiclient.discovery": googleapiclient_discovery,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)

    service_account_file = tmp_path / "service-account.json"
    service_account_file.write_text('{"type":"service_account"}', encoding="utf-8")
    settings = replace(Settings.from_env(), service_account_file=service_account_file)
    connector = GoogleDriveConnector(settings)

    service = connector._get_service()

    assert isinstance(service, FakeBuiltService)
    assert len(refresh_calls) == 1
    assert build_calls[0][0:2] == ("drive", "v3")
    assert build_calls[0][2]["cache_discovery"] is False
    assert build_calls[0][2]["credentials"].valid is True


def test_service_account_scope_mismatch_is_rejected(monkeypatch, tmp_path):
    """Do not build a Drive client when credentials lack the configured read scope."""
    from dataclasses import replace

    class FakeAuthRequest:
        pass

    class FakeCredentials:
        valid = True
        expired = False

        @classmethod
        def from_service_account_file(cls, filename, scopes):
            return cls()

        def refresh(self, request):
            self.valid = True

        def has_scopes(self, scopes):
            return False

    class FakeServiceAccountCredentials:
        from_service_account_file = FakeCredentials.from_service_account_file

    google = types.ModuleType("google")
    google.__path__ = []
    google_auth = types.ModuleType("google.auth")
    google_auth.__path__ = []
    google_auth_transport = types.ModuleType("google.auth.transport")
    google_auth_transport.__path__ = []
    google_auth_requests = types.ModuleType("google.auth.transport.requests")
    google_auth_requests.Request = FakeAuthRequest
    google_oauth2 = types.ModuleType("google.oauth2")
    google_oauth2.__path__ = []
    google_oauth2_credentials = types.ModuleType("google.oauth2.credentials")
    google_oauth2_credentials.Credentials = FakeCredentials
    google_oauth2_service_account = types.ModuleType("google.oauth2.service_account")
    google_oauth2_service_account.Credentials = FakeServiceAccountCredentials
    google_oauth2.service_account = google_oauth2_service_account
    googleapiclient = types.ModuleType("googleapiclient")
    googleapiclient.__path__ = []
    googleapiclient_discovery = types.ModuleType("googleapiclient.discovery")
    googleapiclient_discovery.build = lambda *args, **kwargs: pytest.fail("Drive client must not be built")

    for name, module in {
        "google": google,
        "google.auth": google_auth,
        "google.auth.transport": google_auth_transport,
        "google.auth.transport.requests": google_auth_requests,
        "google.oauth2": google_oauth2,
        "google.oauth2.credentials": google_oauth2_credentials,
        "google.oauth2.service_account": google_oauth2_service_account,
        "googleapiclient": googleapiclient,
        "googleapiclient.discovery": googleapiclient_discovery,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)

    service_account_file = tmp_path / "service-account.json"
    service_account_file.write_text('{"type":"service_account"}', encoding="utf-8")
    settings = replace(Settings.from_env(), service_account_file=service_account_file)
    connector = GoogleDriveConnector(settings)

    with pytest.raises(DriveAuthError, match="do not grant the configured Drive scopes"):
        connector._get_service()


def test_expired_oauth_token_is_refreshed_and_saved_with_private_permissions(monkeypatch, tmp_path):
    from dataclasses import replace

    refresh_calls = []

    class FakeAuthRequest:
        pass

    class FakeOAuthCredentials:
        def __init__(self):
            self.valid = False
            self.expired = True
            self.refresh_token = "refresh-token-placeholder"

        @classmethod
        def from_authorized_user_file(cls, filename, scopes):
            assert filename.endswith("token.json")
            assert scopes == ["https://www.googleapis.com/auth/drive.readonly"]
            return cls()

        def refresh(self, request):
            assert isinstance(request, FakeAuthRequest)
            refresh_calls.append(request)
            self.valid = True
            self.expired = False

        def to_json(self):
            return '{"token":"test-token"}'

        def has_scopes(self, scopes):
            return True

    class FakeServiceAccountCredentials:
        @staticmethod
        def from_service_account_file(*args, **kwargs):
            pytest.fail("Service-account branch should not be selected")

    class FakeBuiltService:
        pass

    google = types.ModuleType("google")
    google.__path__ = []
    google_auth = types.ModuleType("google.auth")
    google_auth.__path__ = []
    google_auth_transport = types.ModuleType("google.auth.transport")
    google_auth_transport.__path__ = []
    google_auth_requests = types.ModuleType("google.auth.transport.requests")
    google_auth_requests.Request = FakeAuthRequest
    google_oauth2 = types.ModuleType("google.oauth2")
    google_oauth2.__path__ = []
    google_oauth2_credentials = types.ModuleType("google.oauth2.credentials")
    google_oauth2_credentials.Credentials = FakeOAuthCredentials
    google_oauth2_service_account = types.ModuleType("google.oauth2.service_account")
    google_oauth2_service_account.Credentials = FakeServiceAccountCredentials
    google_oauth2.service_account = google_oauth2_service_account
    googleapiclient = types.ModuleType("googleapiclient")
    googleapiclient.__path__ = []
    googleapiclient_discovery = types.ModuleType("googleapiclient.discovery")
    googleapiclient_discovery.build = lambda *args, **kwargs: FakeBuiltService()

    for name, module in {
        "google": google,
        "google.auth": google_auth,
        "google.auth.transport": google_auth_transport,
        "google.auth.transport.requests": google_auth_requests,
        "google.oauth2": google_oauth2,
        "google.oauth2.credentials": google_oauth2_credentials,
        "google.oauth2.service_account": google_oauth2_service_account,
        "googleapiclient": googleapiclient,
        "googleapiclient.discovery": googleapiclient_discovery,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)

    token_file = tmp_path / "token.json"
    token_file.write_text('{"expired":true}', encoding="utf-8")
    settings = replace(
        Settings.from_env(),
        service_account_file=None,
        oauth_token_file=token_file,
    )
    connector = GoogleDriveConnector(settings)

    assert isinstance(connector._get_service(), FakeBuiltService)
    assert len(refresh_calls) == 1
    assert token_file.read_text(encoding="utf-8") == '{"token":"test-token"}'
    assert token_file.stat().st_mode & 0o777 == 0o600
