import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Activity, AlertCircle, BookOpen, CheckCircle2, Clock3, Cloud, Database,
  ExternalLink, FileText, Files, Filter, LoaderCircle, Menu, RefreshCw,
  Search, Send, ShieldCheck, Sparkles, Wifi, WifiOff, X, Zap
} from "lucide-react";
import { askQuestion, getDocuments, getHealth, getSyncHistory, syncDrive } from "./api";
import type {
  AskResponse, ChatMessage, DocumentItem, HealthResponse, SyncResult, SyncRun
} from "./types";

type Page = "chat" | "knowledge" | "sync" | "settings";

const quickPrompts = [
  "What is the current refund policy?",
  "What should I do if my work laptop is lost?",
  "Summarize the compliance policy."
];

function readConversation(): ChatMessage[] {
  try {
    const value = sessionStorage.getItem("nimbus-conversation");
    return value ? JSON.parse(value) as ChatMessage[] : [];
  } catch {
    return [];
  }
}

function formatDate(value: string | null | undefined): string {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium", timeStyle: "short"
  }).format(date);
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    indexed: "Indexed", archived: "Archived", restricted_excluded: "Restricted",
    skipped_unsupported: "Unsupported", error: "Processing error", discovered: "Discovered",
    duplicate: "Duplicate", processing: "Processing", completed: "Completed",
    completed_with_errors: "Completed with issues", failed: "Failed", running: "Running"
  };
  return labels[status] ?? status.replaceAll("_", " ");
}

function statusTone(status: string): string {
  if (["indexed", "completed", "ok"].includes(status)) return "positive";
  if (["completed_with_errors", "restricted_excluded", "archived", "discovered"].includes(status)) return "warning";
  if (["failed", "error"].includes(status)) return "negative";
  return "neutral";
}

function StatusPill({ status, label }: { status: string; label?: string }) {
  return <span className={"status-pill " + statusTone(status)}>
    <span className="status-dot" />{label ?? statusLabel(status)}
  </span>;
}

function AnswerCard({ response }: { response: AskResponse }) {
  return <section className="answer-card">
    <div className="answer-heading">
      <span className="answer-mark"><Sparkles size={16} /></span>
      <strong>Nimbus</strong>
      <StatusPill status="ok" label={response.sources.length ? response.sources.length + " sources" : "No sources"} />
    </div>
    <div className="answer-copy">{response.answer}</div>
    <div className="citation-area">
      <div className="citation-title"><BookOpen size={15} /> Sources</div>
      {response.sources.length ? <div className="citation-list">
        {response.sources.map((source) => {
          const locations = source.references?.map((reference) => {
            const pageLabel = reference.page ? "Page " + reference.page : "";
            const sectionLabel = reference.section && reference.section !== pageLabel ? reference.section : "";
            return [pageLabel, sectionLabel, "Chunk " + (reference.chunk_index + 1)]
              .filter(Boolean).join(" · ");
          });
          return <article className="citation-item" key={source.source_id}>
            <FileText size={17} />
            <div className="citation-info">
              <strong>{source.file_name}</strong>
              <span>{source.folder_path || "Root folder"}{locations?.length ? " · " + locations.join(", ") : ""}</span>
            </div>
            {source.web_view_link && <a href={source.web_view_link} target="_blank" rel="noreferrer"
              aria-label={"Open " + source.file_name + " in Google Drive"}><ExternalLink size={15} /></a>}
          </article>;
        })}
      </div> : <p className="no-citations">No source documents were returned for this answer.</p>}
    </div>
  </section>;
}

function DocumentRow({ document }: { document: DocumentItem }) {
  return <div className="document-row">
    <span className="document-icon"><FileText size={18} /></span>
    <div className="document-main">
      <strong>{document.file_name}</strong>
      <span>{document.folder_path || "Root folder"} · {document.source === "gdrive" ? "Google Drive" : document.source}</span>
    </div>
    <div className="document-meta">
      <StatusPill status={document.status} />
      <small>{document.page_count ? document.page_count + " pages" : "—"}</small>
    </div>
    {document.web_view_link && <a href={document.web_view_link} target="_blank" rel="noreferrer"
      aria-label={"Open " + document.file_name} className="document-open"><ExternalLink size={15} /></a>}
  </div>;
}

function SyncStats({ result }: { result: SyncResult }) {
  const hasProcessingFailures = result.processing_failures > 0;
  const stats: [string, number][] = [
    ["Discovered", result.files_discovered], ["Added", result.files_added],
    ["Updated", result.files_updated], ["Renamed", result.files_renamed],
    ["Removed", result.files_deleted], ["Promoted", result.files_promoted],
    ["Skipped", result.files_skipped], ["Failures", result.processing_failures],
    ["Chunks", result.chunks_created]
  ];
  return <div className="sync-result">
    <div className={hasProcessingFailures ? "sync-result-heading with-errors" : "sync-result-heading"}>
      {hasProcessingFailures ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}
      <div><strong>{hasProcessingFailures ? "Synchronization completed with issues" : "Synchronization completed"}</strong>
        <span>Run {result.sync_id.slice(0, 12)} · {result.source}</span></div>
    </div>
    <div className="sync-stats">{stats.map(([label, value]) =>
      <div key={label}><strong>{value}</strong><span>{label}</span></div>)}</div>
    {result.details?.length > 0 && <details className="sync-details">
      <summary>View file-level details</summary>
      {result.details.map((detail, index) => <div className="sync-detail-row"
        key={(detail.file ?? "item") + "-" + index}>
        <span>{detail.file ?? "Drive item"}</span>
        <span>{statusLabel(detail.action ?? "updated")}{detail.reason ? " · " + detail.reason : ""}{detail.error ? " · " + detail.error : ""}</span>
      </div>)}
    </details>}
  </div>;
}

export default function App() {
  const [page, setPage] = useState<Page>("chat");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [counts, setCounts] = useState({ documents: 0, indexed_documents: 0, chunks: 0 });
  const [syncs, setSyncs] = useState<SyncRun[]>([]);
  const [healthError, setHealthError] = useState("");
  const [documentsError, setDocumentsError] = useState("");
  const [syncHistoryError, setSyncHistoryError] = useState("");
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>(readConversation);
  const [question, setQuestion] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [filter, setFilter] = useState("all");
  const [documentSearch, setDocumentSearch] = useState("");
  const [syncConfirm, setSyncConfirm] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncError, setSyncError] = useState("");
  const [syncResult, setSyncResult] = useState<SyncResult | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  const refreshData = useCallback(async (quiet = false) => {
    if (!quiet) setIsRefreshing(true);
    const [healthResult, documentsResult, historyResult] = await Promise.allSettled([
      getHealth(), getDocuments(), getSyncHistory()
    ]);
    if (healthResult.status === "fulfilled") {
      setHealth(healthResult.value);
      setHealthError("");
    } else {
      setHealthError(healthResult.reason instanceof Error ? healthResult.reason.message : "Health check failed.");
    }
    if (documentsResult.status === "fulfilled") {
      setDocuments(documentsResult.value.documents);
      setCounts(documentsResult.value.counts);
      setDocumentsError("");
    } else {
      setDocumentsError(documentsResult.reason instanceof Error ? documentsResult.reason.message : "Could not load documents.");
    }
    if (historyResult.status === "fulfilled") {
      setSyncs(historyResult.value.syncs);
      setSyncHistoryError("");
    } else {
      setSyncHistoryError(historyResult.reason instanceof Error ? historyResult.reason.message : "Could not load sync history.");
    }
    if (!quiet) setIsRefreshing(false);
  }, []);

  // Initial API hydration synchronizes the React view with external backend state.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { void refreshData(); }, [refreshData]);
  useEffect(() => {
    const timer = window.setInterval(() => { void refreshData(true); }, 45_000);
    return () => window.clearInterval(timer);
  }, [refreshData]);
  useEffect(() => {
    try { sessionStorage.setItem("nimbus-conversation", JSON.stringify(messages)); } catch { /* Session storage can be disabled. */ }
  }, [messages]);

  const submitQuestion = useCallback(async (value: string) => {
    const query = value.trim();
    if (query.length < 2 || isAsking) return;
    setQuestion("");
    setIsAsking(true);
    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: "user", content: query };
    setMessages((current) => [...current, userMessage]);
    try {
      const response = await askQuestion(query);
      setMessages((current) => [...current, {
        id: crypto.randomUUID(), role: "assistant", content: response.answer, response
      }]);
    } catch (error) {
      const message = error instanceof Error ? error.message : "The question could not be answered.";
      setMessages((current) => [...current, {
        id: crypto.randomUUID(), role: "assistant", content: message, failed: true
      }]);
    } finally {
      setIsAsking(false);
    }
  }, [isAsking]);

  const handleAskSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void submitQuestion(question);
  };

  const startSync = async () => {
    if (isSyncing) return;
    setSyncConfirm(false);
    setSyncError("");
    setSyncResult(null);
    setIsSyncing(true);
    try {
      const result = await syncDrive();
      setSyncResult(result);
      await refreshData(true);
    } catch (error) {
      setSyncError(error instanceof Error ? error.message : "Google Drive synchronization failed.");
    } finally {
      setIsSyncing(false);
    }
  };

  const google = health?.components.google_drive;
  const driveReady = Boolean(google?.credentials_present && google?.root_folder_configured);
  const filteredDocuments = useMemo(() => documents.filter((document) => {
    const searchMatch = (document.file_name + " " + document.folder_path).toLowerCase()
      .includes(documentSearch.toLowerCase());
    const statusMatch = filter === "all" ||
      (filter === "indexed" ? document.status === "indexed" : document.status !== "indexed");
    return searchMatch && statusMatch;
  }), [documents, documentSearch, filter]);

  const latestSync = syncs[0];
  const navItems: { id: Page; label: string }[] = [
    { id: "chat", label: "Ask Nimbus" },
    { id: "knowledge", label: "Knowledge base" },
    { id: "sync", label: "Drive sync" },
    { id: "settings", label: "Settings" }
  ];
  const title = page === "chat" ? "Your knowledge, connected." :
    page === "knowledge" ? "Knowledge base" :
      page === "sync" ? "Drive sync" : "Settings";

  return <div className="app-shell">
    <header className="app-header">
      <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setPage("chat"); }}>
        <span className="brand-mark">N</span>
        <span className="brand-name">Nimbus <small>RAG</small></span>
      </a>
      <button className="mobile-menu" onClick={() => setMenuOpen((open) => !open)}
        aria-label="Open navigation"><Menu size={19} /></button>
      <nav className={menuOpen ? "main-nav open" : "main-nav"} aria-label="Main navigation">
        {navItems.map((item) => <button key={item.id}
          className={page === item.id ? "nav-item active" : "nav-item"}
          onClick={() => { setPage(item.id); setMenuOpen(false); }}>
          {item.label}
          {item.id === "knowledge" && counts.documents > 0 ? <span className="nav-count">{counts.documents}</span> : null}
        </button>)}
      </nav>
      <div className="header-actions">
        <span className="connection-indicator">
          {health ? <Wifi size={14} /> : <WifiOff size={14} />}
          {health ? (health.status === "ok" ? "Connected" : "Degraded") : "Offline"}
        </span>
        <button className="icon-button" onClick={() => void refreshData()} disabled={isRefreshing}
          aria-label="Refresh workspace"><RefreshCw size={16} className={isRefreshing ? "spin" : ""} /></button>
      </div>
    </header>

    <main className="main-content">
      <section className="workspace-heading">
        <div>
          <p className="eyebrow">NIMBUS RAG WORKSPACE</p>
          {page === "chat"
            ? <h1><span>Your knowledge,</span> <em>connected.</em></h1>
            : <h1>{title}</h1>}
          <p className="page-description">
            {page === "chat" ? "Ask questions about your documents and get answers with source citations." :
              page === "knowledge" ? "Browse documents discovered and indexed by Nimbus." :
                page === "sync" ? "Update your local knowledge index from the configured Google Drive folder." :
                  "Live service status and the current single-operator access model."}
          </p>
        </div>
        {page === "chat" && <button className="text-button" onClick={() => setMessages([])} disabled={!messages.length}>
          <X size={14} /> Clear conversation
        </button>}
        {page === "knowledge" && <button className="primary-button compact-button"
          onClick={() => setPage("sync")}><RefreshCw size={15} /> Sync Drive</button>}
      </section>

      <section className="status-strip" aria-label="Workspace status">
        <div className="status-item">
          <span className={"status-led " + (health ? "online" : "offline")} />
          <div><strong>{health ? "Backend online" : "Backend unavailable"}</strong><small>{health?.app ?? "Waiting for API"}</small></div>
        </div>
        <div className="status-item"><Files size={16} /><div><strong>{counts.documents}</strong><small>Documents tracked</small></div></div>
        <div className="status-item"><FileText size={16} /><div><strong>{counts.indexed_documents}</strong><small>Indexed documents</small></div></div>
        <div className="status-item"><Database size={16} /><div><strong>{counts.chunks}</strong><small>Knowledge chunks</small></div></div>
        <div className="status-item"><Cloud size={16} /><div><strong>{driveReady ? "Configured" : "Not configured"}</strong><small>Google Drive</small></div></div>
        <div className="status-item model-status"><Zap size={16} /><div><strong>{health?.components.ollama?.available ? health.components.ollama.model : "Ollama unavailable"}</strong><small>Ollama LLM</small></div></div>
      </section>

      {healthError && <div className="inline-alert error"><AlertCircle size={16} /><span>{healthError}</span>
        <button onClick={() => void refreshData()}>Retry</button></div>}
      {health?.warnings?.length ? <div className="inline-alert warning">
        <AlertCircle size={16} /><span>{health.warnings.join(" ")}</span>
      </div> : null}

      {page === "chat" && <section className="chat-panel">
        <div className="conversation-area">
          {messages.length === 0 && <div className="chat-empty">
            <div className="welcome-icon"><Sparkles size={22} /></div>
            <h2>What would you like to know?</h2>
            <p>Ask about a policy, process, or document in your indexed knowledge.</p>
          </div>}
          {messages.map((message) => <article className={"message-row " + message.role} key={message.id}>
            <div className={"message-label " + message.role}>{message.role === "assistant" ? "N" : "You"}</div>
            <div className="message-content">
              <strong className="message-author">{message.role === "assistant" ? "Nimbus" : "You"}</strong>
              {message.response ? <AnswerCard response={message.response} /> :
                <div className={message.failed ? "message-bubble failed" : "message-bubble"}>{message.content}</div>}
            </div>
          </article>)}
          {isAsking && <article className="message-row assistant">
            <div className="message-label assistant">N</div>
            <div className="message-content"><strong className="message-author">Nimbus</strong>
              <div className="message-bubble pending"><LoaderCircle className="spin" size={16} /> Searching your documents…</div>
            </div>
          </article>}
          <div className="prompt-list quick-prompt-actions">
            {quickPrompts.map((prompt) => <button key={prompt} onClick={() => void submitQuestion(prompt)}>{prompt}</button>)}
          </div>
        </div>
        <form className="chat-composer" onSubmit={handleAskSubmit}>
          <input value={question} onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask Nimbus a question…" aria-label="Ask Nimbus a question"
            minLength={2} maxLength={4000} />
          <button type="submit" aria-label="Send question" disabled={isAsking || question.trim().length < 2}>
            {isAsking ? <LoaderCircle className="spin" size={17} /> : <Send size={16} />}
            <span>Ask</span>
          </button>
        </form>
        <p className="chat-note"><ShieldCheck size={13} /> Answers are grounded in indexed documents. Conversation stays in this browser session.</p>
      </section>}

      {page === "knowledge" && <section className="simple-panel">
        <div className="panel-toolbar">
          <div><strong>Documents</strong><span>{filteredDocuments.length} of {documents.length} shown</span></div>
          <div className="document-controls">
            <label className="search-field"><Search size={15} />
              <input value={documentSearch} onChange={(event) => setDocumentSearch(event.target.value)}
                placeholder="Search documents" aria-label="Search documents" />
            </label>
            <label className="filter-select"><Filter size={14} /><select value={filter}
              onChange={(event) => setFilter(event.target.value)} aria-label="Filter documents">
              <option value="all">All</option><option value="indexed">Indexed</option><option value="other">Not indexed</option>
            </select></label>
          </div>
        </div>
        {documentsError ? <div className="empty-state error-state"><AlertCircle size={20} />
          <strong>Could not load documents</strong><p>{documentsError}</p>
          <button className="secondary-button" onClick={() => void refreshData()}>Retry</button></div> :
          filteredDocuments.length ? <div className="document-list">
            {filteredDocuments.map((document) => <DocumentRow key={document.file_name + document.folder_path} document={document} />)}
          </div> : <div className="empty-state"><Files size={21} /><strong>No matching documents</strong>
            <p>Try a different search or status filter.</p></div>}
        <p className="panel-note"><ShieldCheck size={13} /> Only metadata is shown. Document text and embeddings remain on the backend.</p>
      </section>}

      {page === "sync" && <section className="simple-panel sync-panel">
        <div className="sync-intro">
          <div className="sync-copy">
            <span className="eyebrow">GOOGLE DRIVE</span>
            <h2>Keep your knowledge current</h2>
            <p>Sync reads the configured Drive folder and updates the local SQLite records and FAISS index. It does not modify files in Google Drive.</p>
          </div>
          <div className="drive-status">
            <Cloud size={20} />
            <div><strong>{driveReady ? "Configuration detected" : "Setup required"}</strong>
              <span>{driveReady ? "Credentials and root folder are configured. OAuth access is checked when sync runs." :
                "Configure Drive credentials and a root folder ID in the backend."}</span></div>
          </div>
          <button className="primary-button" onClick={() => setSyncConfirm(true)}
            disabled={!driveReady || isSyncing || !health}>
            {isSyncing ? <><LoaderCircle className="spin" size={16} /> Syncing…</> : <><RefreshCw size={16} /> Sync Google Drive</>}
          </button>
          {isSyncing && <p className="sync-progress">Nimbus is listing Drive files and processing changes. This may take a few minutes.</p>}
          {syncError && <div className="inline-alert error"><AlertCircle size={16} />{syncError}</div>}
          {syncResult && <SyncStats result={syncResult} />}
        </div>
        <div className="history-section">
          <div className="history-heading"><strong>Recent syncs</strong>
            <button className="text-button" onClick={() => void refreshData()}><RefreshCw size={14} /> Refresh</button></div>
          {syncHistoryError ? <p className="subtle-error">{syncHistoryError}</p> :
            syncs.length ? syncs.map((sync) => <div className="history-row" key={sync.sync_id}>
              <div><strong>{sync.source ?? "Drive"} sync</strong><span>{formatDate(sync.started_at)}</span></div>
              <span>{sync.files_discovered} files · {sync.chunks_created} chunks</span><StatusPill status={sync.status} />
            </div>) : <p className="empty-inline"><Clock3 size={16} /> No sync history is recorded yet.</p>}
          {latestSync && <p className="latest-sync">Last run: {formatDate(latestSync.finished_at ?? latestSync.started_at)}</p>}
        </div>
        {syncConfirm && <div className="modal-backdrop" role="presentation">
          <section className="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="sync-confirm-title">
            <button className="modal-close" onClick={() => setSyncConfirm(false)} aria-label="Close confirmation"><X size={18} /></button>
            <div className="confirm-icon"><RefreshCw size={20} /></div>
            <h2 id="sync-confirm-title">Start Google Drive sync?</h2>
            <p>Nimbus will read the configured Drive folder and update the local document index. Drive files will not be edited or deleted. This operation affects the database connected to the running backend.</p>
            <div className="modal-actions">
              <button className="secondary-button" onClick={() => setSyncConfirm(false)}>Cancel</button>
              <button className="primary-button" onClick={() => void startSync()}><RefreshCw size={15} /> Start sync</button>
            </div>
          </section>
        </div>}
      </section>}

      {page === "settings" && <section className="simple-panel settings-panel">
        <div className="settings-row"><div><strong><Activity size={16} /> Backend API</strong><span>{health?.app ?? "Nimbus RAG API"}</span></div>
          <StatusPill status={health ? health.status : "error"} label={health ? health.status : "Unavailable"} /></div>
        <div className="settings-row"><div><strong><Zap size={16} /> Local AI model</strong>
          <span>{health?.components.ollama?.model ?? "Not reported"}</span></div>
          <StatusPill status={health?.components.ollama?.available ? "ok" : "error"}
            label={health?.components.ollama?.available ? "Available" : "Unavailable"} /></div>
        <div className="settings-row"><div><strong><Database size={16} /> Vector database</strong>
          <span>{(health?.components.vector_store?.backend ?? "Unknown").toUpperCase()} · {health?.components.vector_store?.vectors ?? 0} vectors</span></div>
          <StatusPill status={health?.components.vector_store?.available ? "ok" : "error"}
            label={health?.components.vector_store?.available ? "Available" : "Unavailable"} /></div>
        <div className="settings-row"><div><strong><Cloud size={16} /> Google Drive</strong>
          <span>Read-only Drive scope · {google?.root_folder_configured ? "Root folder configured" : "Root folder not configured"}</span></div>
          <StatusPill status={driveReady ? "ok" : "warning"} label={driveReady ? "Configured" : "Setup required"} /></div>
        <div className="settings-row"><div><strong><ShieldCheck size={16} /> Access model</strong>
          <span>Single operator. User accounts and per-user Drive authorization are not implemented.</span></div>
          <StatusPill status="warning" label="Single operator" /></div>
        <p className="panel-note"><ShieldCheck size={13} /> API keys and Google OAuth tokens stay on the backend. They are never stored in this browser UI.</p>
      </section>}
    </main>
    <footer className="app-footer">Nimbus RAG <span>·</span> Grounded answers. Traceable sources.</footer>
  </div>;
}
