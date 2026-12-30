# Nimbus RAG — Clean Installation

This procedure starts a new local instance without copying an existing database, FAISS index, Google OAuth token or private Docker API key.

## Prerequisites

- macOS / Apple Silicon or a supported Linux host.
- Python 3.12, Node.js 24 and npm.
- Ollama installed locally with the configured model (default llama3.2:3b).
- Tesseract and the required OCR language data for native-host OCR.
- For Drive sync only: a Google Cloud OAuth Desktop client and an explicitly designated Drive folder that the operator may read.

## Install from the repository root

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install --require-hashes -r requirements-bootstrap-lock.txt
    python -m pip install --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu --require-hashes -r requirements-lock.txt
    python -m pip check
    cp .env.example .env
    cd frontend
    npm ci
    npm run typecheck
    npm run lint
    npm test
    npm run build
    cd ..

Do not copy .env, .env.docker, .secrets, data/, model caches or backups from another installation. Keep placeholders in .env until you configure the new installation. APP_API_KEY must remain backend-only; never expose it through VITE_ variables.

## Local model and sample dataset

    ollama list
    ollama pull llama3.2:3b
    python scripts/extract_sample_data.py
    python scripts/index_local_dataset.py

Sample indexing uses local MiniLM embeddings, SQLite and FAISS. The latest clean-clone sample result was 16 files discovered, 9 indexed, 4 skipped, 3 isolated per-file errors (password-protected PDF, corrupt PDF, empty TXT), and 44 chunks. The sample dataset is a fixture and separate from Google Drive content.

## Start and test

    APP_HOST=127.0.0.1 APP_PORT=8000 python main.py

In a second terminal:

    cd frontend
    npm run dev

Open the Vite URL printed by npm (default http://127.0.0.1:5173). Verify GET /health, ask a sample refund question, ask about the scanned Kaveri Logistics agreement and confirm source/page citation, and verify missing/restricted policies abstain without sources. Stop the API, restart and repeat one question to verify persistence.

A clean install without credentials is expected to show Drive unconfigured/degraded. Actual Drive sync requires a new interactive OAuth grant; do not re-use another installation's credentials as proof of a clean authorization workflow.

## Docker alternative

Use docs/DOCKER.md for local Compose. scripts/setup_docker_env.py creates placeholder .env and owner-only .env.docker key without printing it. The backend is not published to a host port; Nginx is bound to 127.0.0.1:5175.
