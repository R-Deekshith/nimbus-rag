# Nimbus RAG Deployment Readiness

## Current deployment status

Nimbus RAG is verified as a local single-operator application. No cloud deployment, public API, paid infrastructure, billing activation or payment-card action was performed as part of this work.

The supported local shape is:

- React/Vite UI on loopback during development.
- FastAPI on loopback.
- Ollama running locally.
- SentenceTransformers model files stored locally.
- SQLite and FAISS stored on the local filesystem.
- Google Drive read access through the configured operator's OAuth or service-account credentials.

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

## Known dependency advisory

The audit on 30 December 2026 upgraded Pillow to the latest PyPI release then available, 13.0.0. `pip-audit` still reports CVE-2026-137940 against that release; the upstream Pillow project had not published a patched stable version at the time of checking. The described trigger is in ImageMath integer division/modulo operations with a crafted mode-I image and a -1 operand. Nimbus does not call Pillow ImageMath in its application code, but the dependency advisory remains open and must be rechecked before public deployment. Do not claim the Python dependency audit is clean.

## Deployment intentionally not performed

No public DNS, managed database, cloud runtime, object storage, CI/CD deployment or paid subscription was configured. Treat these as future work, not completed deliverables.
