# Nimbus RAG — Demo Recording Guide

**Recording status:** PENDING USER. This guide is prepared; no recording has been made by the assistant.
**Target application:** Local Docker Compose UI at http://127.0.0.1:5175
**Suggested filename:** Nimbus-RAG-Demo-v1.0.0.mp4
**Suggested local destination:** demo/Nimbus-RAG-Demo-v1.0.0.mp4 (do not commit it to Git).

## Before recording

1. Start Docker Desktop and Ollama on the Mac.
2. Confirm the configured local Ollama model is available: llama3.2:3b.
3. Start the Docker stack from the repository root with the documented Compose command.
4. Open http://127.0.0.1:5175 and wait for the service status to show healthy.
5. Confirm the dashboard displays 15 tracked documents, 8 indexed documents and 36 chunks, or use the current counts if the index changed.
6. Ensure no modal, error popup or unrelated application is visible.
7. Do not show the ChatGPT browser, developer tools, shell history, environment files, OAuth credential directories or personal Google account profile.

## Recommended recording settings

- Resolution: 1920 × 1080 (16:9).
- Frame rate: 30 fps.
- Format: MP4, H.264 video, AAC audio.
- Audio: clear narration, moderate input level, no background music required.
- Keep the cursor visible where it helps explain a control.
- Use a single continuous take where possible; avoid showing terminal commands containing secrets.

## Demo sequence and expected outcomes

### 1. Open Nimbus RAG

Capture the chat-first home screen and the service status strip.

Narration: Nimbus RAG is a local single-operator retrieval-augmented generation application. Its UI uses a React frontend, FastAPI backend, local embeddings and Ollama.

Show backend online, Ollama available and the indexed document/chunk counts. Do not expose local filesystem paths or secret/config values.

### 2. Show the knowledge base

Open Knowledge base and show document names, types and indexing status. Briefly explain that the files originate from the configured Google Drive folder.

Do not open restricted document contents or show account identifiers, private Drive folder IDs or personal Google account information.

### 3. Ask the refund-policy question

Ask:

What is the current refund policy?

Expected outcome:
- The answer states a 10-day refund window.
- The current source is Refund_Policy.pdf.
- The citation shows page 1.

Show the answer and citation clearly. Do not claim that the language model invented the rule; explain that it is grounded in the indexed source.

### 4. Ask a scanned-document question

Ask:

What are the payment terms and late-delivery penalty in the Kaveri Logistics agreement?

Expected outcome:
- Payment due 45 days from invoice date.
- Late-delivery penalty 2% per week.
- Source: Vendor_Agreement_Scanned.pdf, page 1.

This demonstrates the scanned-PDF OCR path. Keep the citation visible long enough to read.

### 5. Demonstrate Google Drive synchronization

Open Drive sync and explain that the action requires confirmation.

Start synchronization and show the actual response counts. The most recent verified read-only run discovered 15 files, skipped 4 and isolated 3 expected processing failures (password-protected PDF, corrupt PDF, empty TXT); it added/updated/renamed/deleted/promoted 0 files and created 0 chunks because the index was already current. Counts can change if the Google Drive folder changes, so narrate the values actually displayed during the recording.

Do not edit, rename, upload, move or delete anything in the source Google Drive folder.

### 6. Demonstrate evidence-based abstention

Ask:

What is the intern leave entitlement?

Expected outcome:
- Nimbus states that it cannot answer from the currently indexed documents.
- No source citation is presented.

Explain that abstention is intentional when the indexed knowledge base contains no supporting evidence.

### 7. Close with the architecture

Show the dashboard or settings and summarize:
- React + TypeScript + Vite frontend.
- FastAPI backend.
- Read-only Google Drive ingestion.
- PyMuPDF/Tesseract document extraction and OCR.
- SentenceTransformers all-MiniLM-L6-v2 embeddings.
- FAISS vector retrieval and SQLite metadata.
- Ollama llama3.2:3b local answer generation.

State explicitly that this version is a local single-operator application, not a multi-user SaaS service.

## Privacy checklist

Before sharing the recording, review every frame for:
- Google account email, avatar, profile menu or personal Drive account name.
- OAuth client JSON, access tokens, refresh tokens, API keys or any secret.
- Local home-directory username or unrelated file paths.
- Restricted HR/compensation content.
- Personal file names or unrelated browser tabs.
- Shell history, .env, .env.docker, .secrets or credential dialogs.
- Notifications, private messages, email or unrelated windows.

Trim or blur any accidental exposure before sharing. Never upload a raw recording that shows a credential.

## Before handing the file over

1. Play the complete exported MP4 from beginning to end.
2. Confirm the voice and UI are in sync.
3. Confirm the resolution, duration and file size.
4. Confirm the recording contains the real Nimbus frontend and real responses, not mock data or Swagger.
5. Upload the finished recording in this chat after the engineering/release readiness message. The assistant will then inspect it, validate playback and privacy, and attach it to the existing GitHub Release as an asset. The video will not be committed to the repository history.
