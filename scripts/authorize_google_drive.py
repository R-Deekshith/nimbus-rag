from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.settings import Settings  # noqa: E402


def main() -> int:
    settings = Settings.from_env()
    settings.prepare_directories()
    if not settings.oauth_client_secrets_file or not settings.oauth_client_secrets_file.exists():
        print("OAuth client file not found. Set GOOGLE_OAUTH_CLIENT_SECRETS_FILE in .env.")
        return 2
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Google OAuth libraries are missing. Run: pip install -r requirements.txt")
        return 2

    flow = InstalledAppFlow.from_client_secrets_file(
        str(settings.oauth_client_secrets_file), scopes=list(settings.drive_scopes)
    )
    credentials = flow.run_local_server(host="127.0.0.1", port=0, access_type="offline", prompt="consent")
    settings.oauth_token_file.write_text(credentials.to_json(), encoding="utf-8")
    settings.oauth_token_file.chmod(0o600)
    print(f"Google Drive authorization saved to {settings.oauth_token_file}")
    print("Keep this file private. It is excluded from Git by .gitignore.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
