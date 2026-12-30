from __future__ import annotations

import io
import logging
from collections import deque
from typing import Any

from config.settings import Settings
from models import (
    DocumentProcessingError,
    DriveAuthError,
    DriveFile,
    DrivePermissionError,
)

logger = logging.getLogger(__name__)
GOOGLE_FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"


class GoogleDriveConnector:
    """Read-only recursive Google Drive connector using OAuth or a service account."""

    def __init__(self, settings: Settings, service: Any | None = None):
        self.settings = settings
        self._service = service

    def _get_service(self):
        if self._service is not None:
            return self._service
        try:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
        except ImportError as exc:
            raise DriveAuthError(
                "Google Drive client libraries are missing. Install requirements.txt."
            ) from exc

        credentials = None
        if self.settings.service_account_file and self.settings.service_account_file.exists():
            credentials = service_account.Credentials.from_service_account_file(
                str(self.settings.service_account_file), scopes=list(self.settings.drive_scopes)
            )
            try:
                # Service-account credentials are not valid until their first token refresh.
                credentials.refresh(Request())
            except Exception as exc:
                raise DriveAuthError(
                    f"Google service-account authentication failed: {type(exc).__name__}. "
                    "Check the JSON key, Drive API enablement and shared-folder permissions."
                ) from exc
        else:
            token_file = self.settings.oauth_token_file
            if token_file.exists():
                credentials = Credentials.from_authorized_user_file(str(token_file), list(self.settings.drive_scopes))
            if credentials and credentials.expired and credentials.refresh_token:
                try:
                    credentials.refresh(Request())
                    token_file.write_text(credentials.to_json(), encoding="utf-8")
                    token_file.chmod(0o600)
                except Exception as exc:
                    raise DriveAuthError(
                        "Saved Google OAuth token could not be refreshed. Re-authorize with "
                        "python scripts/authorize_google_drive.py."
                    ) from exc

        if not credentials or not credentials.valid:
            raise DriveAuthError(
                "Google Drive is not authorized. Configure GOOGLE_OAUTH_CLIENT_SECRETS_FILE and run "
                "python scripts/authorize_google_drive.py, or configure GOOGLE_SERVICE_ACCOUNT_FILE."
            )
        if hasattr(credentials, "has_scopes") and not credentials.has_scopes(list(self.settings.drive_scopes)):
            raise DriveAuthError(
                "Saved Google credentials do not grant the configured Drive scopes. Re-authorize the app."
            )

        self._service = build("drive", "v3", credentials=credentials, cache_discovery=False)
        return self._service

    def list_files(self, root_folder_id: str) -> list[DriveFile]:
        service = self._get_service()
        discovered: list[DriveFile] = []
        seen_files: set[str] = set()
        pending = deque([(root_folder_id, "")])
        seen_folders = {root_folder_id}

        while pending:
            parent_id, parent_path = pending.popleft()
            page_token = None
            while True:
                try:
                    response = service.files().list(
                        q=f"'{parent_id}' in parents and trashed = false",
                        pageSize=1000,
                        pageToken=page_token,
                        orderBy="name",
                        fields=(
                            "nextPageToken,files(id,name,mimeType,modifiedTime,md5Checksum,parents,"
                            "webViewLink,trashed,size,shortcutDetails)"
                        ),
                        supportsAllDrives=True,
                        includeItemsFromAllDrives=True,
                    ).execute()
                except Exception as exc:  # noqa: BLE001 - normalize Drive API client exceptions at this boundary.
                    self._raise_drive_error(exc, f"Unable to list children of Drive folder {parent_id}")

                for item in response.get("files", []):
                    file_id = str(item.get("id", ""))
                    name = str(item.get("name", "Unnamed file"))
                    mime_type = str(item.get("mimeType", "application/octet-stream"))
                    folder_path = f"{parent_path}/{name}".strip("/")
                    if mime_type == GOOGLE_FOLDER_MIME:
                        if file_id and file_id not in seen_folders:
                            seen_folders.add(file_id)
                            pending.append((file_id, folder_path))
                        continue
                    if item.get("trashed") or not file_id or file_id in seen_files:
                        continue
                    seen_files.add(file_id)
                    discovered.append(DriveFile(
                        file_id=file_id,
                        name=name,
                        mime_type=mime_type,
                        modified_time=item.get("modifiedTime"),
                        checksum_hint=item.get("md5Checksum"),
                        folder_path=parent_path,
                        web_view_link=item.get("webViewLink"),
                        parents=tuple(item.get("parents") or ()),
                        raw_metadata=item,
                    ))
                page_token = response.get("nextPageToken")
                if not page_token:
                    break

        return discovered

    def download_file(self, file: DriveFile) -> bytes:
        service = self._get_service()
        is_pdf = file.mime_type.casefold() == "application/pdf" or file.name.casefold().endswith(".pdf")
        max_pdf_bytes = self.settings.pdf_max_bytes
        if is_pdf:
            try:
                declared_size = int(file.raw_metadata.get("size") or 0)
            except (TypeError, ValueError):
                declared_size = 0
            if declared_size > max_pdf_bytes:
                raise DocumentProcessingError(
                    f"PDF exceeds the configured size limit ({max_pdf_bytes} bytes); download was skipped."
                )
        try:
            if file.mime_type == GOOGLE_DOC_MIME:
                request = service.files().export_media(fileId=file.file_id, mimeType="text/plain")
            else:
                request = service.files().get_media(fileId=file.file_id, supportsAllDrives=True)
            try:
                from googleapiclient.http import MediaIoBaseDownload
            except ImportError as exc:
                raise DriveAuthError("google-api-python-client is not installed.") from exc
            buffer = io.BytesIO()
            chunk_size = min(1024 * 1024, max_pdf_bytes + 1) if is_pdf else 1024 * 1024
            downloader = MediaIoBaseDownload(buffer, request, chunksize=chunk_size)
            done = False
            while not done:
                _, done = downloader.next_chunk()
                if is_pdf and buffer.tell() > max_pdf_bytes:
                    raise DocumentProcessingError(
                        f"PDF exceeds the configured size limit ({max_pdf_bytes} bytes); download was stopped."
                    )
            return buffer.getvalue()
        except DocumentProcessingError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize download/auth exceptions at this boundary.
            self._raise_drive_error(exc, f"Unable to download Drive file {file.name} ({file.file_id})")
            raise AssertionError("unreachable")

    @staticmethod
    def _raise_drive_error(exc: Exception, message: str) -> None:
        status = getattr(getattr(exc, "resp", None), "status", None)
        if status in (401, 403):
            raise DrivePermissionError(f"{message}: Google Drive returned HTTP {status}. Check OAuth scopes and access.") from exc
        if status == 404:
            raise DrivePermissionError(f"{message}: Drive file or folder was not found or is inaccessible.") from exc
        raise RuntimeError(f"{message}: {type(exc).__name__}: {exc}") from exc
