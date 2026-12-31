# Nimbus RAG Deployment Readiness

## Current deployment status

Nimbus RAG is a local single-operator application. Supported launch modes are native macOS services and a local Docker Compose package. No cloud deployment, public API, paid infrastructure, billing activation or payment-card action is authorized or required.

The supported local shape is:

- React/Vite UI on loopback during development.
- FastAPI on loopback.
- Ollama running locally.
- SentenceTransformers model files stored locally.
- SQLite and FAISS stored on the local filesystem.
- Google Drive read access through the configured operator's OAuth or service-account credentials.
- Docker Compose: frontend/Nginx bound to 127.0.0.1:5175 by default; backend is reachable only on the internal Compose network; Nginx injects the API key server-side; SQLite/FAISS, model cache and refreshable OAuth token use separate persistent named volumes. See the Docker guide.

## Local run

1. Install the Python requirements in a virtual environment.
2. Configure the root `.env` without committing it.
3. Start Ollama and pull the configured model.
4. Complete the Google Drive OAuth flow and verify the read-only scope.
5. Start the FastAPI process.
6. Run the Vite frontend using its local server-side API proxy.

See [README](../README.md), [Frontend guide](FRONTEND.md) and [API reference](API.md).

## Requirements before any hosted deployment

The present app is not safe to expose directly to the public internet as a multi-user service. Before hosting:

- Design real user authentication and authorization.
- Implement per-user Drive OAuth and token lifecycle, tenant isolation and query-time document ACL enforcement.
- Replace the development Vite proxy with a production backend-for-frontend or reverse proxy. Do not embed `APP_API_KEY`, OAuth tokens, service-account JSON or restricted-access keys in browser code.
- Configure explicit HTTPS origins in `CORS_ALLOWED_ORIGINS`; never use wildcard CORS for authenticated endpoints.
- Keep API, database, vector index, model cache and OAuth tokens on private storage with backups and owner-only credentials.
- Define a key rotation, refresh/revocation and incident-response process.
- Add request rate limits, audit logging, resource limits, health monitoring and background-job handling.
- Select infrastructure capable of hosting the embedding model and local LLM, or deliberately design a different inference service. That architecture change would need its own privacy, cost, timeout and security review.
- Run the full backend, frontend and real-model test matrix in the target environment.
- Use a managed secret store and CI secret scanning; never put secrets in GitHub Actions variables that are exposed to client builds.
- Review the current dependency/security advisories before deploying.

## Network binding safeguards

The backend defaults to `127.0.0.1`. Configuration validation refuses non-loopback binding unless `APP_API_KEY` contains at least 32 non-whitespace characters. This is a minimum startup guard, not a substitute for TLS, user authentication, rate limiting, or network isolation.

CORS is configured by an explicit comma-separated `CORS_ALLOWED_ORIGINS` list. Origins must be HTTP(S) origins without a path, query or fragment; `*` is rejected. The default list contains only local development origins.

## Static frontend serving

After `cd frontend && npm ci && npm run build`, the API can mount `frontend/dist` at `/`. This is convenient for a local single-operator install when API-key enforcement is not enabled. With `APP_API_KEY` configured, do not rely on the static browser client to authenticate; use a trusted server-side proxy/BFF.

## Dependency security status

The earlier Pillow CVE-2026-137940 exposure was removed from Nimbus dependency inputs and lockfiles on 30 December 2026. The prior Pillow dependency was used only through pytesseract in scanned-PDF OCR. OCR now uses PyMuPDF built-in Page.get_textpage_ocr with the system Tesseract executable and language data. Pillow and pytesseract are absent from requirements.txt, requirements-prod.in and both compiled lockfiles; a regression test rejects their reintroduction into runtime OCR source. The scanned vendor agreement OCR test passed on macOS and inside the final Apple Silicon Docker image. pip-audit against both complete pinned/hash-locked requirement sets using OSV reported no known vulnerabilities. The original upstream Pillow advisory remains relevant if Pillow is reintroduced; re-audit each dependency change and release. See [Security audit](SECURITY_AUDIT.md), including the outstanding container OS-package exception.

The app still requires the system Tesseract installation and language data configured by OCR_LANGUAGE and TESSDATA_PREFIX (when set). Docker installs the English Tesseract package by default; additional OCR languages must be added to the image explicitly.

## Local launch verification

The Docker Compose build, health checks, local Ollama answer/citation, scanned-PDF OCR, read-only Google Drive sync through the UI, all 13 real-model evaluation cases, restart persistence and backup restore have been exercised on the target Apple Silicon Mac. Latest exact counts and integrity evidence are in VERIFICATION_REPORT.md.

## Container OS-package security risk

The backend Docker image is based on Debian 13 Trixie and remains non-clean in Trivy: 40 distinct HIGH and one CRITICAL OS-package CVE are marked affected (95 HIGH package records plus one CRITICAL package record). The frontend Alpine image had zero findings. The runtime controls and package applicability are documented in SECURITY_AUDIT.md, but the user has not accepted the residual security risk. The backend runs UID 999 with all capabilities dropped, no-new-privileges, a read-only root filesystem and only the intended persistent volumes writable; the only host-published entry is Nginx on 127.0.0.1. Do not treat these mitigations as resolution or approval to publish the backend image. Release is blocked pending explicit user acceptance or patched package verification.

## Deployment intentionally not performed

No public DNS, managed database, public cloud runtime, object storage, multi-user identity provider or paid subscription was configured. Treat these as future work, not completed deliverables.
