# Nimbus RAG — Local Docker Deployment

Docker Compose packages the local single-operator application. It does not create a multi-user SaaS deployment. The backend uses a digest-pinned Chainguard Wolfi base; Python 3.12.16, Tesseract 5.5.2, the English OCR data, libgomp and CA certificates are installed at explicit package versions. The frontend uses its separately pinned base and npm ci. Python application dependencies are hash-locked; pip is pinned to 26.3.1 with a SHA-256 hash in requirements-bootstrap-lock.txt. Re-run Trivy after every base-image or OS-package update.

## Prerequisites

- Docker Desktop for Apple Silicon or another supported Docker Engine.
- Ollama running on the Mac with `llama3.2:3b` available.
- A root `.env` configured from `.env.example`.
- For live Drive synchronization, the read-only OAuth client and token in `.secrets/`.

The backend connects to Ollama through Docker Desktop's `host.docker.internal:11434`. The Ollama API is not published by this Compose stack. Only the frontend is published, bound to `127.0.0.1:5175` by default. Change `NIMBUS_DOCKER_FRONTEND_PORT` in the private `.env.docker` when that port is already in use.

## First-time setup

From the repository root:

```bash
python3 scripts/setup_docker_env.py
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker up -d --build
docker compose --env-file .env.docker ps
```

The setup script creates `.env` from `.env.example` only when absent and generates a random Docker API key in the ignored, owner-only `.env.docker`. It never prints the key and does not overwrite an existing valid key or existing `.env`.

Open `http://127.0.0.1:5175`. The Nginx container injects the API key into requests to the backend server-side. The key is not part of the React bundle or browser storage. The backend port is not published to the host.

The first backend start may download the configured SentenceTransformers model into the persistent `nimbus-model-cache` volume. Ensure Ollama is already running locally and has the configured model:

```bash
ollama list
ollama pull llama3.2:3b
```

## Backend container hardening

The backend runs as the non-root nimbus account (UID 999). Compose drops all Linux capabilities, sets no-new-privileges, makes the container root filesystem read-only, limits the process count to 256, and provides only a bounded /tmp tmpfs with noexec,nosuid,nodev. The writable mounts are limited to SQLite/FAISS data, the embedding-model cache and the refreshable OAuth-token volume. The frontend is the only host-published service and is bound to 127.0.0.1.

The current backend image is built from the digest-pinned Wolfi base. On 31 December 2026, Trivy reported no unresolved/actionable CRITICAL or HIGH vulnerabilities in either the Wolfi OS package target or the Python package target. The unfiltered report still includes one HIGH setuptools 70.3.0 metadata record marked fixed (fixed version 78.1.1); direct runtime inspection confirms setuptools 84.2.1 is installed. The old Debian 13.8 findings are retained as historical evidence in SECURITY_AUDIT.md and do not describe the current image. This does not make the application a public multi-user service: retain the loopback-only deployment boundary and do not expose it to a LAN or internet without a separate identity/authorization design.

## PDF/OCR resource limits

The backend limits PDF input to 25 MiB and 100 pages by default. OCR DPI is validated from 72 to 300 (default 220). OCR runs in a dedicated worker process with a 45-second default wall-clock deadline; OCR_TIMEOUT_SECONDS can be set up to 300 seconds. Worker and Tesseract child processes are terminated on timeout and the worker's private temporary directory is removed. Google Drive PDFs are size-checked before download and guarded again during chunked transfer. Docker smoke checks execute as UID 999 with a read-only container root and bounded /tmp tmpfs.

Configure PDF_MAX_BYTES, PDF_MAX_PAGES, OCR_DPI and OCR_TIMEOUT_SECONDS in the backend environment; see docs/OCR.md. The image includes English Tesseract data (eng). Additional languages require an explicit package addition and regression test.

## Data and credentials

- SQLite and FAISS persist in the Docker-managed named volume `nimbus-rag-data` (separate from the native Mac `./data/` files).
- Refreshed Google OAuth token state persists in `nimbus-rag-oauth-token`; it is not part of the application data volume or Git.
- Embedding model files persist in the named `nimbus-model-cache` volume.
- Google OAuth client configuration is mounted read-only from `./.secrets/`.
- The initial token is copied on first start into the separate writable `nimbus-rag-oauth-token` volume with mode `0600`. OAuth refreshes are persisted in that private volume; the source `.secrets/` mount stays read-only.
- Runtime data and all secrets are excluded from the Docker build context and Git.
- Do not add credentials to Dockerfiles, image layers, frontend `VITE_*` variables, or the Git repository.

The backend container is non-root and hardened as described above. The backend API key is required because the backend binds to the container network; Nginx is the only published entry point and forwards the key internally.

## Operations

```bash
# View service state
docker compose --env-file .env.docker ps

# Follow logs
docker compose --env-file .env.docker logs -f --tail=200

# Stop without deleting persistent data
docker compose --env-file .env.docker down

# Rebuild after code changes
docker compose --env-file .env.docker up -d --build
```

Do not use docker compose down -v unless intentionally deleting application data, model cache and OAuth token state. The named volumes nimbus-rag-data, nimbus-model-cache and nimbus-rag-oauth-token are preserved by normal down; down -v removes all three, so do not use -v during routine shutdown.

## OAuth token lifecycle

The original client-secret and token files stay read-only in `.secrets/`. On first startup the entrypoint copies the token into the writable named token volume. Google OAuth can then refresh and persist the access token without changing the original host credential file.

To re-seed the Docker token after you re-authorize Google Drive on the host, stop the stack, preserve the old token volume as a backup, remove only the token file from the named volume, and start the stack again. The entrypoint will copy the newly authorized `.secrets/token.json`. Never print the token or add it to a repository commit.

## Backup and restore

Stop the stack before copying SQLite and FAISS so there is no active writer. The named volume is deliberately separate from the native Mac data directory.

```bash
docker compose --env-file .env.docker down
mkdir -p backups
docker run --rm --user 0 \
  -v nimbus-rag-data:/data:ro \
  -v "$PWD/backups:/backups" \
  --entrypoint tar nimbus-rag-backend -czf /backups/nimbus-rag-data.tar.gz -C /data .
```

To restore into the named volume, preserve the existing volume first, stop the stack, then extract the verified matching archive:

```bash
docker volume create nimbus-rag-data
docker run --rm --user 0 \
  -v nimbus-rag-data:/data \
  -v "$PWD/backups:/backups:ro" \
  --entrypoint /bin/sh nimbus-rag-backend -c 'tar -xzf /backups/nimbus-rag-data.tar.gz -C /data && chown -R 999:999 /data'
```

Start the stack and verify SQLite integrity, foreign keys, FAISS vector count and exact vector-ID parity before accepting the restored instance. Confirm the container user ID with `docker compose run --rm --no-deps backend id` before restore if the Dockerfile's user changes in a future release.
## Troubleshooting

- **Backend unhealthy:** inspect `docker compose logs backend`; verify `.env` values, writable `data/`, model download availability, and Tesseract installation.
- **Ollama unavailable:** make sure Ollama is running on the Mac and that `host.docker.internal:11434` is reachable from the backend container. This Compose file does not expose Ollama.
- **Drive unavailable:** verify the OAuth client and token exist under `.secrets/`, the configured root folder ID is correct, and the token has only the `drive.readonly` scope.
- **Frontend cannot reach API:** check the frontend container logs and ensure `.env.docker` has a valid generated key; rerun the setup script only if the file is absent/invalid.
- **OCR unavailable:** install the Tesseract executable and requested language pack in the backend image/host.

## Security boundary

This is still a local single-operator application. The proxy key is a local boundary, not user identity. The app does not enforce per-user Google Drive ACLs or tenant isolation. Do not expose the Compose ports to a LAN or internet. A public multi-user deployment requires a separate authentication, authorization, per-user OAuth, document ACL, tenant isolation, secrets, TLS, rate-limit and operations design.
