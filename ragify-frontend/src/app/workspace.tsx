"use client";

import {
  ArrowDownToLine, ArrowRight, ArrowUp, BookOpen, Braces, Check, ChevronLeft, ChevronRight,
  FileText, LibraryBig, Mic, Search, Square, Trash2, Upload, Volume2, X,
} from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { useVoice } from "./voice";
import PageReview from "./page-review";
import "./workspace.css";

const api = "/api/ragify";
const documentsUrl = "/workspaces/local/documents";

type Document = {
  id: string;
  name: string;
  status: "queued" | "extracting" | "indexing" | "ready" | "failed";
  pages: number | null;
  unread_pages: number | null;
  error: string | null;
};
type Evidence = {
  evidence_id: string;
  document_id: string;
  document_name: string;
  page: number;
  bbox: [number, number, number, number];
  text: string;
  kind: string;
  score: number;
};
type Result = {
  status: "answered" | "insufficient_evidence";
  answer: string;
  claims: { text: string; sources: string[] }[];
  evidence: Evidence[];
  trace: {
    mode: string; model: string; regions_considered: number; retrieval_ms: number; total_ms: number;
    sparse_candidates: number; dense_candidates: number;
  };
};
type Preview = { documentId: string; page: number; evidence?: Evidence };
type Mode = "sparse" | "dense" | "hybrid";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(api + path, { cache: "no-store", ...options });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail :
      "The workspace could not reach the backend. Check that RAGIFY is running.");
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>;
}

export default function Workspace() {
  const [docs, setDocs] = useState<Document[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [backend, setBackend] = useState<"unknown" | "offline" | "passages" | "ollama">("unknown");
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [question, setQuestion] = useState("");
  const [lastQuestion, setLastQuestion] = useState("");
  const [mode, setMode] = useState<Mode>("sparse");
  const [result, setResult] = useState<Result>();
  const [preview, setPreview] = useState<Preview>();
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [queryError, setQueryError] = useState("");
  const [lab, setLab] = useState(false);
  const [compare, setCompare] = useState(false);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const activeQuery = useRef<AbortController | null>(null);
  const firstLoad = useRef(true);
  const voice = useVoice();
  const ready = docs.filter(doc => doc.status === "ready" && selected.includes(doc.id));
  const open = docs.find(doc => doc.id === preview?.documentId);

  useEffect(() => {
    let stale = false;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const [list, health] = await Promise.all([
          request<Document[]>(documentsUrl),
          request<{ answer_mode: "ollama" | "passages"; voice_enabled?: boolean }>("/health"),
        ]);
        if (stale) return;
        setDocs(list);
        setBackend(health.answer_mode);
        setVoiceEnabled(health.voice_enabled === true);
        if (firstLoad.current) {
          firstLoad.current = false;
          setSelected(list.map(doc => doc.id));
        }
      } catch {
        if (!stale) setBackend("offline");
      } finally {
        if (!stale) timer = setTimeout(refresh, 1100);
      }
    }
    void refresh();
    return () => { stale = true; clearTimeout(timer); activeQuery.current?.abort(); };
  }, []);

  function clearAnswer() {
    activeQuery.current?.abort();
    voice.reset();
    setBusy(false);
    setResult(undefined);
    setLastQuestion("");
    setQueryError("");
  }

  async function upload(files: File[]) {
    if (!files.length || uploading) return;
    setUploading(true);
    setUploadError("");
    const errors: string[] = [];
    for (const file of files) {
      const form = new FormData();
      form.append("file", file);
      try {
        const item = await request<{ document_id: string }>(documentsUrl, { method: "POST", body: form });
        clearAnswer();
        setSelected(previous => [...new Set([...previous, item.document_id])]);
      } catch (error) {
        errors.push(file.name + " · " + (error as Error).message);
      }
    }
    setUploadError(errors.join("\n"));
    setUploading(false);
    if (input.current) input.current.value = "";
  }

  async function remove(doc: Document) {
    if (!window.confirm("Remove " + doc.name + " from this workspace?")) return;
    try {
      await request("/documents/" + doc.id, { method: "DELETE" });
      clearAnswer();
      setDocs(previous => previous.filter(item => item.id !== doc.id));
      setSelected(previous => previous.filter(id => id !== doc.id));
      setPreview(previous => previous?.documentId === doc.id ? undefined : previous);
      setUploadError("");
    } catch (error) {
      setUploadError((error as Error).message);
    }
  }

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!question.trim() || busy || backend === "offline") return;
    if (compare && (ready.length < 2 || ready.length > 5)) return;
    voice.reset();
    const controller = new AbortController();
    activeQuery.current = controller;
    setBusy(true);
    setLastQuestion(question.trim());
    setResult(undefined);
    setPreview(undefined);
    setQueryError("");
    try {
      const next = await request<Result>("/query", {
        method: "POST", signal: controller.signal, headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ document_ids: ready.map(doc => doc.id), question: question.trim(), mode, compare }),
      });
      if (!controller.signal.aborted) setResult(next);
    } catch (error) {
      if (!controller.signal.aborted) setQueryError((error as Error).message);
    } finally {
      if (activeQuery.current === controller && !controller.signal.aborted) setBusy(false);
    }
  }

  function showEvidence(evidence: Evidence) {
    setLab(false);
    setPreview({ documentId: evidence.document_id, page: evidence.page, evidence });
  }

  return (
    <div className="research-workspace">
      <aside className="library" aria-label="Document library">
        <div className="wordmark"><span className="mark"><LibraryBig size={19}/></span><strong>RAGIFY</strong></div>
        <div className="library-heading"><div><h2>Library</h2><p>PDF documents</p></div><span>{docs.length}</span></div>
        <label className={"upload-zone" + (dragging ? " dragging" : "")}
          onDragOver={event => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={event => {
            event.preventDefault();
            setDragging(false);
            void upload(Array.from(event.dataTransfer.files));
          }}>
          <input ref={input} type="file" accept=".pdf,application/pdf" multiple
            aria-label="Upload PDFs" disabled={uploading}
            onChange={event => void upload(Array.from(event.currentTarget.files ?? []))}/>
          <Upload size={17}/><strong>{uploading ? "Uploading…" : "Upload PDFs"}</strong>
          <span>Drop files here · up to 25 MB each</span>
        </label>
        {uploadError && <p className="library-error" role="alert">{uploadError}</p>}
        <div className="document-list">
          {docs.map(doc => (
            <div className="document-item" key={doc.id}>
              <label className="document-check">
                <input type="checkbox" aria-label={"Search " + doc.name} checked={selected.includes(doc.id)}
                  disabled={doc.status !== "ready"}
                  onChange={event => {
                    const checked = event.currentTarget.checked;
                    clearAnswer();
                    setSelected(previous => checked ? [...previous, doc.id] : previous.filter(id => id !== doc.id));
                  }}/>
                <Check size={12}/>
              </label>
              <button className="document-name" disabled={!doc.pages} title={doc.error ?? doc.name}
                onClick={() => {
                  setLab(false);
                  setPreview({ documentId: doc.id, page: 1 });
                }}>
                <strong>{doc.name}</strong>
                <span>{doc.status === "ready" && doc.unread_pages ? doc.unread_pages + " to review" :
                  doc.status === "ready" ? doc.pages + (doc.pages === 1 ? " page" : " pages") :
                  doc.error ?? doc.status}</span>
              </button>
              <button className="icon-button delete-document" aria-label={"Remove " + doc.name}
                onClick={() => void remove(doc)}><Trash2 size={15}/></button>
            </div>
          ))}
        </div>
        <footer className="library-footer">
          <span className={"status-dot " + backend}/>
          {backend === "offline" ? "Backend offline" : backend === "unknown" ? "Connecting" : "Local workspace"}
        </footer>
      </aside>

      <main className="work-area">
        <header className="workspace-bar">
          <div><BookOpen size={17}/> <span>Research workspace</span></div>
          <button type="button" className={"lab-toggle" + (lab ? " active" : "")}
            onClick={() => setLab(!lab)} aria-pressed={lab}><Braces size={15}/> Developer Lab</button>
        </header>
        <div className="research-columns">
          <section className="question-column">
            <div className="query-area">
              {!lastQuestion ? (
                <div className="empty-research">
                  <div className="research-icon"><Search size={33} strokeWidth={1.45}/></div>
                  <h1>{compare ? "Compare your sources." : "Ask your documents."}</h1>
                  <p>{compare ? "Choose two to five PDFs. Each source must support a citation before a comparison is returned." :
                    "Select PDFs to search, or open a page to transcribe a scan or describe a diagram."}</p>
                  <button onClick={() => input.current?.click()}>Add a document <ArrowRight size={16}/></button>
                </div>
              ) : (
                <div className="answer-area">
                  <h1>{lastQuestion}</h1>
                  <div aria-live="polite">
                    {busy && <p className="answer-state">Searching selected documents…</p>}
                    {queryError && <p className="query-error" role="alert">{queryError}</p>}
                    {result?.status === "insufficient_evidence" && <p className="answer-state">{result.answer}</p>}
                    {result?.claims.map((claim, index) => <p className="claim" key={index}>
                      {claim.text}
                      {claim.sources.map(id => {
                        const ordinal = result.evidence.findIndex(evidence => evidence.evidence_id === id);
                        return ordinal >= 0 && <button key={id} className="inline-citation"
                          aria-label={"Open citation " + (ordinal + 1)}
                          onClick={() => showEvidence(result.evidence[ordinal])}>{ordinal + 1}</button>;
                      })}
                    </p>)}
                  </div>
                  {voiceEnabled && result?.status === "answered" && (
                    <div className="voice-playback">
                      <button className="voice-control" type="button"
                        onClick={() => voice.state === "synthesizing" || voice.audioUrl
                          ? voice.reset() : void voice.speak(result.answer)}>
                        {voice.state === "synthesizing" || voice.audioUrl ? <Square size={14}/> : <Volume2 size={15}/>}
                        {voice.state === "synthesizing" ? "Cancel speech" : voice.audioUrl
                          ? "Clear audio" : "Read aloud"}
                      </button>
                      <small>Read aloud sends the answer text to Smallest AI.</small>
                      {voice.audioUrl && <audio ref={voice.audio} controls autoPlay src={voice.audioUrl}
                        aria-label="Spoken answer" />}
                    </div>
                  )}
                  {!!result?.evidence.length && <div className="citation-list">
                    <h2>Sources</h2>
                    {result.evidence.map(evidence => <button key={evidence.evidence_id}
                      className="citation-card" onClick={() => showEvidence(evidence)}>
                      <FileText size={17}/><span><strong>{evidence.document_name}</strong>
                        <small>Page {evidence.page} · {evidence.kind === "text" ? "Passage" : evidence.kind}</small>
                      </span><ArrowRight size={15}/></button>)}
                  </div>}
                </div>
              )}
            </div>
            <form className="composer" onSubmit={ask}>
              <div className="research-modes">
                {[false, true].map(value => <button type="button" key={String(value)}
                  aria-pressed={compare === value}
                  onClick={() => { clearAnswer(); setCompare(value); }}>{value ? "Compare" : "Ask"}</button>)}
                {compare && <small>Select 2–5 PDFs</small>}
              </div>
              <label className="sr-only" htmlFor="question">Question</label>
              <textarea id="question" placeholder="Ask about your selected PDFs…" value={question}
                maxLength={2000} onChange={event => setQuestion(event.target.value)}
                onKeyDown={event => {
                  if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}/>
              {voiceEnabled && <p className="voice-notice" aria-live="polite">
                {voice.state === "recording" ? "Recording. Click stop to transcribe and review your question."
                  : voice.state === "transcribing" ? "Transcribing with Smallest AI…"
                  : "Microphone recordings are sent to Smallest AI when you stop recording."}
              </p>}
              {voice.error && <p className="voice-error" role="alert">{voice.error}</p>}
              <div className="composer-controls">
                <span>{ready.length} selected · {backend === "passages" ? "Extracted passages" : "Ollama"}</span>
                {voiceEnabled && <button className="voice-control" type="button"
                  aria-label={voice.state === "recording" ? "Stop and transcribe" :
                    voice.state === "transcribing" || voice.state === "permission" ? "Cancel recording" : "Record question"}
                  aria-pressed={voice.state === "recording"}
                  disabled={backend === "offline" || busy}
                  onClick={() => {
                    if (voice.state === "recording") voice.finish();
                    else if (voice.state === "permission" || voice.state === "transcribing") voice.reset();
                    else void voice.record(text => setQuestion(text.slice(0, 2000)));
                  }}>
                  {["recording", "transcribing", "permission"].includes(voice.state)
                    ? <Square size={15}/> : <Mic size={17}/>}
                </button>}
                <select aria-label="Retrieval mode" value={mode} onChange={event => {
                  clearAnswer();
                  setMode(event.target.value as Mode);
                }}>
                  <option value="sparse">Keyword</option><option value="dense">Semantic</option>
                  <option value="hybrid">Hybrid</option>
                </select>
                <button type="submit" aria-label="Ask question" disabled={!question.trim() || busy || backend === "offline" ||
                  (compare && (ready.length < 2 || ready.length > 5))}>
                  <ArrowUp size={19}/>
                </button>
              </div>
            </form>
          </section>

          <aside className="evidence-panel" aria-label={lab ? "Developer Lab" : "Evidence viewer"}>
            <header className="panel-heading">
              {lab ? <Braces size={17}/> : <FileText size={17}/>}
              <h2>{lab ? "Developer Lab" : "Evidence viewer"}</h2>
              {(preview || lab) && <button className="icon-button" aria-label={lab ? "Close Developer Lab" : "Close page"}
                onClick={() => lab ? setLab(false) : setPreview(undefined)}><X size={17}/></button>}
            </header>
            {lab ? result ? (
              <dl className="trace-list">
                {Object.entries(result.trace).map(([key, value]) => <div key={key}>
                  <dt>{key.replaceAll("_", " ")}</dt><dd>{value}</dd>
                </div>)}
              </dl>
            ) : <p className="panel-placeholder">Ask a question to see the retrieval mode, candidate counts, and response time.</p>
            : preview && open ? (
              <>
                <div className="preview-toolbar">
                  <strong title={open.name}>{open.name}</strong>
                  <div>
                    <button className="icon-button" aria-label="Previous page" disabled={preview.page <= 1}
                      onClick={() => setPreview({ documentId: open.id, page: preview.page - 1 })}><ChevronLeft size={16}/></button>
                    <span>Page {preview.page} of {open.pages}</span>
                    <button className="icon-button" aria-label="Next page" disabled={preview.page >= (open.pages ?? 0)}
                      onClick={() => setPreview({ documentId: open.id, page: preview.page + 1 })}><ChevronRight size={16}/></button>
                    <a className="icon-button" aria-label="Open full-size page" target="_blank" rel="noreferrer"
                      href={api + "/documents/" + open.id + "/pages/" + preview.page}><ArrowDownToLine size={16}/></a>
                  </div>
                </div>
                <div className="preview-scroller">
                  <div className="pdf-page">
                    {/* The backend rasterizes the original PDF page with a matching coordinate space. */}
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={api + "/documents/" + open.id + "/pages/" + preview.page}
                      alt={open.name + ", page " + preview.page}/>
                    {preview.evidence && !["description","transcript"].includes(preview.evidence.kind) && (() => {
                      const [left, top, right, bottom] = preview.evidence.bbox;
                      return <span className="pdf-highlight" aria-label="Cited region"
                        style={{ left: left * 100 + "%", top: top * 100 + "%",
                          width: (right - left) * 100 + "%", height: (bottom - top) * 100 + "%" }}/>;
                    })()}
                  </div>
                  {preview.evidence && <blockquote>
                    {["description", "transcript"].includes(preview.evidence.kind) &&
                      <strong>Reviewed {preview.evidence.kind} · Whole page<br/></strong>}
                    {preview.evidence.text}
                  </blockquote>}
                  <PageReview key={open.id + "/" + preview.page}
                    url={api + "/documents/" + open.id + "/pages/" + preview.page}
                    onSaved={() => { clearAnswer(); setPreview({ documentId: open.id, page: preview.page }); }}/>
                </div>
              </>
            ) : (
              <div className="evidence-empty"><FileText size={28} strokeWidth={1.4}/><p>Select a document or citation to preview its page.</p></div>
            )}
          </aside>
        </div>
      </main>
    </div>
  );
}
