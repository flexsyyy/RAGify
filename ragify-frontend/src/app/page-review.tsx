"use client";

import { useEffect, useRef, useState } from "react";
import { ScanText, Image as Figure } from "lucide-react";

type Kind = "transcript" | "description";
type Review = {
  revision: number | null;
  text: string | null;
  kind: Kind | null;
  original: string | null;
  model: string | null;
  searchable: boolean;
};

async function read<T>(url: string, options: RequestInit): Promise<T> {
  const response = await fetch(url, { cache: "no-store", ...options });
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Page review unavailable. Try again.");
  }
  return data;
}

export default function PageReview({ url, onSaved }: { url: string; onSaved: () => void }) {
  const [review, setReview] = useState<Review>();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [original, setOriginal] = useState("");
  const [model, setModel] = useState("");
  const [kind, setKind] = useState<Kind>("transcript");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const lifetime = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    lifetime.current = controller;
    const { signal } = controller;
    read<Review>(url + "/review", { signal })
      .then(value => { if (!signal.aborted) setReview(value); })
      .catch(reason => { if (!signal.aborted) setError(reason.message); });
    return () => controller.abort();
  }, [url]);

  function edit() {
    setDraft(review?.text ?? "");
    setKind(review?.kind ?? "transcript");
    setModel(review?.model ?? "manual");
    setOriginal(review?.original ?? "");
    setEditing(true);
  }

  async function analyze(type: Kind) {
    const signal = lifetime.current!.signal;
    setBusy("Reading page locally…");
    setError("");
    try {
      const value = await read<{ text: string; model: string }>(
        url + "/analyze?kind=" + type, { method: "POST", signal });
      if (signal.aborted) return;
      setDraft(value.text);
      setOriginal(value.text);
      setModel(value.model);
      setKind(type);
      setEditing(true);
    } catch (reason) {
      if (!signal.aborted) setError((reason as Error).message);
    } finally {
      if (!signal.aborted) setBusy("");
    }
  }

  async function save() {
    const signal = lifetime.current!.signal;
    setError("");
    setBusy("Saving…");
    const payload = { text: draft.trim(), revision: review?.revision ?? 0, kind, original, model };
    try {
      const result = await read<{ revision: number }>(url + "/review", {
        method: "PUT", signal, headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (signal.aborted) return;
      setReview({ ...payload, revision: result.revision, searchable: true });
      setEditing(false);
      onSaved();
    } catch (reason) {
      if (!signal.aborted) setError((reason as Error).message);
    } finally {
      if (!signal.aborted) setBusy("");
    }
  }

  return <section className="page-review">
    <h3>Page intelligence</h3>
    {review && !editing && <>
      {review.revision ? <details>
        <summary>Reviewed {review.kind} · v{review.revision}</summary>
        <p>{review.text}</p>
      </details> : <p>{review.searchable ? "Add a reviewed reading of this page." : "This page needs text before it can be searched."}</p>}
      <div className="review-actions">
        <button disabled={!!busy} onClick={() => void analyze("transcript")}><ScanText size={15}/>Transcribe</button>
        <button disabled={!!busy} onClick={() => void analyze("description")}><Figure size={15}/>Describe</button>
        <button disabled={!!busy} onClick={edit}>{review.revision ? "Edit" : "Enter text"}</button>
      </div>
    </>}
    {editing && <>
      <p>{model} · Check this {kind} against the page. Saving replaces any previous review for this page.</p>
      <textarea aria-label="Reviewed page text" rows={7} maxLength={16000}
        value={draft} disabled={!!busy} onChange={event => setDraft(event.target.value)}/>
      <div className="review-actions">
        <button disabled={!!busy || !draft.trim()} onClick={() => void save()}>Confirm and index</button>
        <button disabled={!!busy} onClick={() => setEditing(false)}>Cancel</button>
      </div>
    </>}
    {busy && <p role="status">{busy}</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
