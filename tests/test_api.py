from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

from api.main import create_app
from models import DriveFile
from tests.helpers import FakeEmbedder, FakeLLM


class OneFileConnector:
    source_name = "gdrive"
    def __init__(self):
        self.file = DriveFile("api-doc", "policy.txt", "text/plain", "1", "a1", "Policies")
    def list_files(self, root_folder_id=None):
        return [self.file]
    def download_file(self, file):
        return b"The refund policy allows returns within fourteen days of delivery."


def test_health_and_ask_endpoints(settings):
    app = create_app(settings, connector=OneFileConnector(), embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["app"] == "Nimbus RAG"
    sync_report = app.state.sync.sync()
    assert sync_report["files_added"] == 1
    response = client.post("/ask", json={"query": "What is the refund policy?"})
    assert response.status_code == 200
    body = response.json()
    assert "Grounded answer" in body["answer"]
    assert body["sources"][0]["file_name"] == "policy.txt"


def test_api_key_protection(settings):
    secured = replace(settings, app_api_key="test-secret")
    app = create_app(secured, connector=OneFileConnector(), embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    assert client.post("/ask", json={"query": "refund"}).status_code == 401
    assert client.post("/ask", headers={"X-API-Key": "test-secret"}, json={"query": "refund"}).status_code == 200


def test_restricted_documents_require_separate_key(settings):
    secure_settings = replace(settings, index_restricted=True, restricted_access_api_key="restricted-secret")
    app = create_app(secure_settings, connector=OneFileConnector(), embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    denied = client.post("/ask", json={"query": "salary", "include_restricted": True})
    assert denied.status_code == 403
    allowed = client.post("/ask", headers={"X-Restricted-Access-Key": "restricted-secret"},
                          json={"query": "salary", "include_restricted": True})
    assert allowed.status_code == 200


def test_sync_drive_requires_root_folder_configuration(settings):
    no_root = replace(settings, drive_root_folder_id=None)
    app = create_app(no_root, connector=OneFileConnector(), embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    response = client.post("/sync-drive")
    assert response.status_code == 400


def test_post_sync_drive_with_mocked_google_connector(settings):
    from connectors.google_drive import GoogleDriveConnector

    class MockGoogleDriveConnector(GoogleDriveConnector):
        source_name = "gdrive"
        def __init__(self):
            self.settings = settings
        def list_files(self, root_folder_id):
            return [DriveFile("mock-drive-id", "policy.txt", "text/plain", "1", "etag-1", "Policies")]
        def download_file(self, file):
            return b"The current refund policy allows returns within 10 days."

    app = create_app(settings, connector=MockGoogleDriveConnector(), embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    response = client.post("/sync-drive")
    assert response.status_code == 200
    report = response.json()
    assert report["files_added"] == 1
    assert report["files_discovered"] == 1
    assert report["chunks_created"] >= 1
    assert report["source"] == "gdrive"



def test_importing_app_factory_does_not_initialize_global_production_app():
    import api.main as api_module

    # Only the root ASGI entry point creates the concrete app. Importing the
    # factory in tests/tools must not touch the default SQLite or FAISS files.
    assert callable(api_module.create_app)
    assert not hasattr(api_module, "app")


def test_documents_and_sync_history_are_real_read_only_metadata(settings):
    app = create_app(settings, connector=OneFileConnector(),
                     embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    app.state.sync.sync()

    documents = client.get("/documents")
    assert documents.status_code == 200
    body = documents.json()
    assert body["counts"] == {"documents": 1, "indexed_documents": 1, "chunks": 1}
    assert body["documents"][0]["file_name"] == "policy.txt"
    assert body["documents"][0]["status"] == "indexed"
    assert "chunk_text" not in body["documents"][0]
    assert "embedding" not in body["documents"][0]

    history = client.get("/sync-history")
    assert history.status_code == 200
    assert history.json()["syncs"][0]["files_discovered"] == 1
    assert history.json()["syncs"][0]["files_added"] == 1


def test_metadata_endpoints_require_the_configured_api_key(settings):
    secured = replace(settings, app_api_key="metadata-test-key")
    app = create_app(secured, connector=OneFileConnector(),
                     embedder=FakeEmbedder(), llm=FakeLLM())
    client = TestClient(app)
    assert client.get("/documents").status_code == 401
    assert client.get("/sync-history").status_code == 401
    headers = {"X-API-Key": "metadata-test-key"}
    assert client.get("/documents", headers=headers).status_code == 200
    assert client.get("/sync-history", headers=headers).status_code == 200


def test_create_app_enforces_security_configuration_before_startup(settings):
    import pytest

    unsafe = replace(settings, app_host="0.0.0.0", app_api_key=None)
    with pytest.raises(ValueError, match="APP_API_KEY"):
        create_app(unsafe, connector=OneFileConnector(), embedder=FakeEmbedder(), llm=FakeLLM())

    invalid_cors = replace(settings, cors_allowed_origins=("*",))
    with pytest.raises(ValueError, match="CORS_ALLOWED_ORIGINS"):
        create_app(invalid_cors, connector=OneFileConnector(), embedder=FakeEmbedder(), llm=FakeLLM())
