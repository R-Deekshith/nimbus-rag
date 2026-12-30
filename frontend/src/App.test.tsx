import { beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import type { HealthResponse, DocumentsResponse, SyncHistoryResponse, AskResponse, SyncResult } from "./types";

const api = vi.hoisted(() => ({
  getHealth: vi.fn(), getDocuments: vi.fn(), getSyncHistory: vi.fn(),
  askQuestion: vi.fn(), syncDrive: vi.fn()
}));
vi.mock("./api", () => api);

const health: HealthResponse = {
  status: "ok", app: "Nimbus RAG",
  components: {
    sqlite: true,
    vector_store: { available: true, backend: "faiss", vectors: 36 },
    embedding_model: { configured: true, installed: true, model: "sentence-transformers/all-MiniLM-L6-v2", loaded: true },
    ollama: { available: true, model: "llama3.2:3b" },
    google_drive: { credentials_present: true, root_folder_configured: true },
    ocr: { enabled: true }
  },
  counts: { documents: 15, indexed_documents: 8, chunks: 36 }, warnings: []
};
const docs: DocumentsResponse = {
  counts: health.counts,
  documents: [{
    file_name: "Refund_Policy.pdf", source: "gdrive", folder_path: "Policies", status: "indexed",
    page_count: 1, indexed_at: "2026-12-30T05:00:00Z", modified_time: null,
    web_view_link: "https://drive.google.com/file/d/demo/view", is_archived: false, is_restricted: false
  }]
};
const history: SyncHistoryResponse = { syncs: [] };
const answer: AskResponse = {
  answer: "Customers may request a refund within 10 days of delivery.",
  sources: [{
    source_id: "S1", doc_id: "doc-1", file_name: "Refund_Policy.pdf", folder_path: "Policies",
    source: "gdrive", web_view_link: "https://drive.google.com/file/d/demo/view",
    references: [{ page: 1, section: "Refund window", chunk_index: 0 }]
  }],
  retrieved_chunks: [], retrieval: {}, cached: false
};
const syncResult: SyncResult = {
  sync_id: "sync-test-001", source: "gdrive", files_discovered: 15, files_added: 1,
  files_updated: 2, files_renamed: 0, files_deleted: 0, files_promoted: 0,
  files_skipped: 4, processing_failures: 0, chunks_created: 3, details: []
};

beforeEach(() => {
  cleanup();
  vi.clearAllMocks();
  api.getHealth.mockResolvedValue(health);
  api.getDocuments.mockResolvedValue(docs);
  api.getSyncHistory.mockResolvedValue(history);
  api.askQuestion.mockResolvedValue(answer);
  api.syncDrive.mockResolvedValue(syncResult);
});

describe("Nimbus workspace", () => {
  it("renders actual dashboard metrics and service status", async () => {
    render(<App />);
    expect(await screen.findByText("Your knowledge,")).toBeInTheDocument();
    expect(await screen.findByText("Documents tracked")).toBeInTheDocument();
    expect(screen.getByText("Indexed documents")).toBeInTheDocument();
    expect(screen.getByText("Knowledge chunks")).toBeInTheDocument();
    expect(screen.getAllByText("15").length).toBeGreaterThan(0);
    expect(screen.getAllByText("36").length).toBeGreaterThan(0);
    expect(screen.getByText("Backend online")).toBeInTheDocument();
  });

  it("keeps the send action disabled for empty and one-character questions", async () => {
    const user = userEvent.setup();
    render(<App />);
    const input = await screen.findByRole("textbox", { name: "Ask Nimbus a question" });
    const send = screen.getByRole("button", { name: "Send question" });
    expect(send).toBeDisabled();
    await user.type(input, "a");
    expect(send).toBeDisabled();
    expect(api.askQuestion).not.toHaveBeenCalled();
  });

  it("shows an explicit Ollama-unavailable state without hiding the workspace", async () => {
    api.getHealth.mockResolvedValueOnce({
      ...health,
      status: "degraded",
      components: { ...health.components, ollama: { available: false, model: "llama3.2:3b" } },
      warnings: ["Ollama unavailable."]
    });
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Settings" }));
    expect(await screen.findByText("Local AI model")).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();
  });

  it("submits a question and renders the answer with document/page citations", async () => {
    const user = userEvent.setup();
    render(<App />);
    const input = await screen.findByRole("textbox", { name: "Ask Nimbus a question" });
    await user.type(input, "What is the current refund policy?");
    await user.click(screen.getByRole("button", { name: "Send question" }));
    expect(await screen.findByText(/Customers may request a refund/)).toBeInTheDocument();
    expect(screen.getAllByText("Refund_Policy.pdf").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Page 1/).length).toBeGreaterThan(0);
    expect(api.askQuestion).toHaveBeenCalledWith("What is the current refund policy?");
  });

  it("shows backend errors in the conversation instead of hiding them", async () => {
    api.askQuestion.mockRejectedValueOnce(new Error("Model server unavailable."));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: /What is the current refund policy/ }));
    expect(await screen.findByText("Model server unavailable.")).toBeInTheDocument();
  });

  it("requires confirmation and displays real sync response counts", async () => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Drive sync" }));
    await user.click(screen.getByRole("button", { name: "Sync Google Drive" }));
    expect(screen.getByRole("dialog", { name: "Start Google Drive sync?" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Start sync" }));
    expect(await screen.findByText("Synchronization completed", { exact: true })).toBeInTheDocument();
    expect(screen.getByText(/Run sync-test-00/)).toBeInTheDocument();
    expect(api.syncDrive).toHaveBeenCalledTimes(1);
  });

  it("marks a mixed sync with document failures as completed with issues", async () => {
    api.syncDrive.mockResolvedValueOnce({
      ...syncResult,
      files_added: 1,
      processing_failures: 1,
      details: [
        { file: "Good.pdf", action: "added", chunks: 2 },
        { file: "Corrupt.pdf", action: "failed", error: "Malformed PDF" }
      ]
    });
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Drive sync" }));
    await user.click(screen.getByRole("button", { name: "Sync Google Drive" }));
    await user.click(screen.getByRole("button", { name: "Start sync" }));
    expect(await screen.findByText("Synchronization completed with issues")).toBeInTheDocument();
    expect(screen.getByText("Failures", { exact: true })).toBeInTheDocument();
    expect(screen.queryByText("Synchronization completed", { exact: true })).not.toBeInTheDocument();
  });

  it("shows a useful degraded state when the backend is unreachable", async () => {
    api.getHealth.mockRejectedValueOnce(new Error("Cannot reach Nimbus RAG."));
    render(<App />);
    expect(await screen.findByText("Backend unavailable")).toBeInTheDocument();
    expect(await screen.findByText("Cannot reach Nimbus RAG.")).toBeInTheDocument();
  });
});