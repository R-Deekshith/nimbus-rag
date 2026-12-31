from __future__ import annotations

import secrets
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOTENV = ROOT / ".env"
DOCKER_ENV = ROOT / ".env.docker"
EXAMPLE = ROOT / ".env.example"


def read_key(path: Path) -> str | None:
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("NIMBUS_DOCKER_API_KEY="):
            return line.split("=", 1)[1].strip()
    return None


def main() -> int:
    if not DOTENV.exists():
        shutil.copyfile(EXAMPLE, DOTENV)
        DOTENV.chmod(0o600)
        print("Created .env from .env.example; review local Google Drive settings before syncing.")
    else:
        DOTENV.chmod(0o600)
        print("Preserved existing .env and enforced owner-only permissions.")

    current = read_key(DOCKER_ENV)
    if current and len(current) >= 32:
        current_text = DOCKER_ENV.read_text(encoding="utf-8")
        if "NIMBUS_DOCKER_FRONTEND_PORT=" not in current_text:
            with DOCKER_ENV.open("a", encoding="utf-8") as stream:
                stream.write("NIMBUS_DOCKER_FRONTEND_PORT=5175\n")
        DOCKER_ENV.chmod(0o600)
        print("Existing Docker API key is present and was preserved with owner-only permissions.")
        return 0

    key = secrets.token_urlsafe(48)
    newline = chr(10)
    DOCKER_ENV.write_text(
        f"# Local-only Docker proxy secret. Do not commit or share.{newline}"
        f"NIMBUS_DOCKER_API_KEY={key}{newline}"
        f"NIMBUS_DOCKER_FRONTEND_PORT=5175{newline}",
        encoding="utf-8",
    )
    DOCKER_ENV.chmod(0o600)
    print("Generated .env.docker with a strong key (value not displayed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
