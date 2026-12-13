# RAGIFY V2

**Product plan and engineering handoff for SOL** · 13 December 2026 · Planning only

The [setup guide](RAGIFY-V2-SETUP.md) describes the current build. The V1 paths in the source map refer to Git history. The last pre-cleanup revision is `52f835f`.

RAGIFY is a research workspace with a student mode. Its signature task is to check a handwritten claim against a textbook, show both passages, explain the discrepancy aloud and ask a follow-up question that tests the correction.

**Start here, SOL.** Once asked to implement, begin with [M0 and M1](#delivery-plan). Demonstrate a question answered from the second of two PDFs with a clickable highlight on the correct page. This proves the document lifecycle, retrieval scope and evidence model before adding voice or verification. Keep the original projects runnable wherever possible and record any existing failures.

## Decisions and open questions

| Decision | Direction |
|---|---|
| Audience | Portfolio reviewers and researchers, with a dedicated student workflow |
| Product | Keep RAGIFY as the working name. Use one Next.js workspace and a FastAPI backend. |
| Migration | Adapt Hisham's backend as the foundation. Bring over RAGIFY's OCR and local inference. Preserve attribution and document original contributions. |
| Hardware | RTX 2060 Super confirmed. Measure available VRAM, CPU, RAM and disk before sizing models. |
| Inference | Hybrid by default with explicit control over outbound data. Support local text chat independently of cloud services. |
| Voice | Smallest AI for optional speech recognition and synthesis. Account capabilities, cost limits and voices remain unverified. |
| Delivery | Prioritize a reproducible portfolio demonstration. No fixed deadline. |
| Open choices | Cloud LLM, model sizes, visual design, deployment host and GPU concurrency. Decide from benchmarks and available credentials. |

The tools and interfaces below are proposed defaults. No runtime, model quality, latency or integration results have been established.

## Portfolio demonstration

Use a small, shareable fixture comprising a textbook excerpt, a paper containing a diagram and a handwritten page. Include a deliberate mistake and an ambiguous handwritten word.

1. Upload the three PDFs. Watch each progress through extraction and indexing. Select the paper and ask by voice for an explanation of its diagram.
2. RAGIFY opens the figure while speaking. Interrupt it and ask how the notes describe the same concept. Expand document selection explicitly if needed.
3. Compare the handwritten crop and the textbook passage side by side. Correct a mistaken OCR transcription. Rerun verification and show which finding changed.
4. Start a mock viva from the remaining discrepancy. Answer aloud and receive feedback tied to the cited passage.
5. Open Developer Lab. Compare dense retrieval with hybrid retrieval and reranking on the same question. Show candidate ranks, evidence, elapsed times and actual model choices.

The demonstration should also include an unanswered question. RAGIFY should explain what evidence is missing.

## Source map and migration boundaries

The current repository is the destination. The read-only reference is `C:\Users\aqeeb talib\Documents\hisham rag\multimodal-rag`. Paths in the second column are relative to the named project. Findings come from static inspection.

| Project | Source | Observation and action |
|---|---|---|
| RAGIFY | `ragify-backend/main.py` | Upload returns a temporary path and processing accepts a path. Replace the client-facing path with a server-issued document ID. |
| RAGIFY | `ragify-backend/rag_core.py` | Per-file collections are written but only the first is searched. Pages are joined and every chunk gets page 1. Capture regression tests before migration. |
| RAGIFY | `ragify-backend/rag_core.py` | Preserve the Ollama baseline with Nomic embeddings and Llama 3.2. Separate model failures from successful answers and empty retrieval. |
| RAGIFY | `ragify-backend/handwrittingocr.py` | Wrap EasyOCR and TrOCR behind a region-aware interface. Preserve original crops and reviewable transcriptions. |
| RAGIFY | `ragify-frontend/src/app/app/page.tsx` and `ragify-frontend/ragify-working/src/app/app/page.tsx` | Outer page simulates answers. Nested page calls an API client missing from the inspected tree. Use the nested UI as a candidate, validate its build and consolidate into one app. |
| Hisham | `backend/app/services/ingestion/pipeline.py` | Adapt parent/child chunking, image and table processing. Preserve coordinates before splitting or summarizing. |
| Hisham | `backend/app/services/retrieval/hybrid_retriever.py` and `backend/app/services/rrf.py` | Preserve dense, sparse, hybrid and hybrid_rerank modes for direct comparisons. Carry workspace filters through every branch. |
| Hisham | `backend/app/api/routes/query.py` and `backend/app/services/generation/answer_generator.py` | Retain source handling, empty-result behavior and tracing. Extend output to link individual claims to evidence. |
| Hisham | `backend/app/services/llm/providers.py`, `backend/app/repositories/`, `db/db.sql` | Inspect provider, storage, tenancy and schema assumptions before transplanting modules. Add a local Ollama adapter. |
| Hisham | `backend/tests/unit/` | Carry over applicable tests with the modules. Add RAGIFY-specific fixtures and scope tests. |

**Migration discipline.** Record the reference revision if available and the paths reused. Keep the original MIT notice from Hisham's `LICENSE` with reused code and record modifications in a third-party notices file. Exclude secrets, uploaded documents, database contents, caches and local environments. Keep V2 data in a separate namespace. Reindex original files because V1 metadata cannot reconstruct lost page boundaries. Preserve the V1 index for comparison and rollback.

## Architecture

```mermaid
flowchart TD
    UI[Next.js workspace and PDF viewer] --> API[FastAPI]
    UI <-->|Audio and transcript events| Voice[Voice gateway]
    Voice <-->|Opt-in audio and spoken text| Speech[Smallest AI]
    Voice --> API
    API --> Jobs[Ingestion worker]
    Jobs --> Extract[Native text, OCR, images and tables]
    Extract --> Store[Files and evidence metadata]
    Store --> Index[Dense, sparse and visual indexes]
    API --> Router[Scoped query router]
    Router --> Search[Retrieve, fuse and rerank]
    Index --> Search
    Search --> Answer[Generate and verify claims]
    Answer --> API
    API --> UI
    Search --> Trace[Developer Lab]
    Answer --> Trace
```

### Deployment choices

- **Minimum local profile.** Next.js, FastAPI, a bounded ingestion worker, local files, PostgreSQL, Qdrant and Ollama. Start with one GPU job at a time. Measure peak VRAM before increasing concurrency.
- **Integration risk.** Hisham's Compose configuration expects Supabase Cloud. Identify dependencies on its storage, authentication and client APIs. Plain PostgreSQL requires adapters and schema tests. Prove the local path with one repository round trip before importing the full pipeline.
- **Hybrid search.** Start with Hisham's Elasticsearch BM25 adapter if it fits available RAM. Keep sparse retrieval replaceable. Benchmark a lighter implementation if needed. Use rank fusion before cross-encoder reranking.
- **Model selection.** Keep Nomic as a baseline. Benchmark a BGE text encoder, a lightweight reranker and CLIP for figure retrieval. Evaluate page-level visual models only after measuring memory and accuracy. Version indexes by model, dimension and extraction configuration.
- **Optional services.** Add graph storage, distributed queues and external observability only when their feature is scheduled. Isolate disabled dependencies so text chat can start without them.

## Evidence and API contracts

The evidence record is the shared contract for search, citations, OCR review, voice actions and evaluation. A proposed example follows. Values are illustrative.

```json
{
  "evidence_id": "ev_42",
  "workspace_id": "ws_demo",
  "document_id": "doc_notes",
  "revision": 2,
  "kind": "handwriting",
  "page": 7,
  "bbox": [0.12, 0.31, 0.83, 0.39],
  "text": "TCP is connectionless",
  "extraction": "trocr",
  "review_state": "confirmed",
  "parent_id": "page_notes_7"
}
```

- Use one-based PDF page numbers. Normalize boxes as left, top, right, bottom against the displayed page after rotation, with the origin at top left. Test rotated and cropped pages at multiple zoom levels.
- Keep separate regions for multi-page evidence. When coordinates are missing, offer a page link and label it as page-level evidence. Never fabricate a precise highlight.
- Preserve figure crops, captions, table headers, cells and units. Distinguish generated descriptions from source text. A calculation should expose its inputs and operation.
- Store original OCR and user edits separately. A correction creates a revision, invalidates dependent findings and refreshes retrieval. Keep historical citations tied to their revision.

| Proposed interface | Expected behavior |
|---|---|
| `POST /v2/workspaces/{id}/documents` | Accept a PDF, return opaque document and job IDs, deduplicate identical uploads within the workspace. |
| `GET /v2/jobs/{id}` | Report queued, extracting, indexing, ready or failed. Include retryable error details without local paths. |
| `POST /v2/query` | Accept workspace, selected documents, conversation, question and retrieval mode. Return answer, claims, evidence references and trace ID. |
| `PATCH /v2/evidence/{id}` | Save an OCR correction against the expected revision. Reject stale edits. |
| `POST /v2/verify` | Compare selected notes against selected references. Return findings with evidence from both sides. |
| `WS /v2/voice` | Exchange audio, transcript, turn ID, interruption, playback and validated UI action events. |
| `DELETE /v2/documents/{id}` | Immediately exclude the document from queries and clean up derived indexes, crops and cached results. |

Derive accessible workspaces on the server. Apply filters before retrieval, including parent lookups, caches and graph traversal. Treat an empty selection as no documents. Distinguish insufficient evidence from provider failure. Never return an answer from an unselected document.

## Intelligence workflows

### Retrieval and verification

1. Resolve follow-ups against the current conversation and selected evidence. Route exact terms to sparse search, concepts to dense search, figures to visual search and comparisons to separate searches per document.
2. Fuse by evidence ID, rerank and retain source diversity. Expand to parent context within the same scope. Allow one bounded reformulation if evidence is insufficient, then abstain.
3. Break the response into checkable claims. Link each to supporting passages. For comparisons, align entity, population, metric, units, date and experimental conditions before classifying disagreement.
4. Use deterministic checks for numbers and units where possible. Evaluate an inference model for textual support. Return supported, contradicted, insufficient evidence or needs OCR review. Show the reasoning in terms of source excerpts.
5. Test with a true conflict, a paraphrase, mismatched years, different datasets and ambiguous handwriting. Two accuracy figures from different datasets alone do not establish a contradiction.

### Voice and viva

Start with push-to-talk, an editable transcript and interruptible playback. Add continuous conversation after turn cancellation is reliable. Use [Smallest Pulse](https://docs.smallest.ai/model-cards/speech-to-text/pulse) for recognition and [Lightning streaming TTS](https://docs.smallest.ai/models/text-to-speech/streaming) for synthesis. Keep credentials on the backend. Check account access before using live services.

- Give every turn an ID. On interruption stop playback, cancel pending synthesis and discard late audio and UI events from that turn.
- Speak verified sentences. Keep citations visible. Allow only navigation actions such as opening an authorized evidence region or comparing selected passages. Validate targets server-side and in the UI.
- Make microphone state and outbound data visible. Send only microphone audio to speech recognition and approved spoken text to synthesis. Default to no raw audio retention. In local mode disable external calls. On speech outages keep text chat usable.
- For viva mode, derive a rubric from confirmed evidence before asking a question. Show the transcript for correction, grade each criterion against its sources and offer a follow-up on missing concepts. Let the user review uncertain grades.

## Delivery plan

These are implementation milestones for a future execution session. Each row includes the demonstration required to close it.

| Milestone | Work | Acceptance check |
|---|---|---|
| M0 · Baseline | Inventory hardware and dependencies, record source versions, isolate V2 storage, prepare fixtures and baseline tests. | Record V1 results or reproducible blockers. Include a second-document question, page 2 citation and unavailable Ollama case. |
| M1 · Working text path | One frontend, upload by ID, local indexing, scoped retrieval, Ollama chat and PDF viewer. | Upload two PDFs. Find a unique phrase on page 2 of the second. Click through to the correct highlight. Deselect it and verify abstention. |
| M2 · Multimodal ingestion | Extract native text, figures, tables and handwriting by region. Add OCR review. | A mixed PDF retains native text, exposes a figure crop and table units, and updates search after an OCR correction. |
| M3 · Hybrid retrieval | Integrate sparse and visual search, rank fusion, reranking and traces. | Replay the same test set across four retrieval modes. Inspect candidate ranks and demonstrate workspace isolation. |
| M4 · Conversational workspace | Add voice streaming, interruptions, typed fallback and evidence navigation. | Interrupt an answer, change documents and verify the old turn cannot speak or navigate. Simulate a provider outage. |
| M5 · Verification | Build claim comparison, evidence pairs and OCR review states. | Detect a deliberate mistake. Leave ambiguous writing ungraded. Avoid false conflicts from noncomparable metrics. |
| M6 · Adaptive queries | Add follow-up resolution, routing and bounded retries. | Inspect routing for a figure, exact term and comparison. Confirm the retry ceiling on an unanswerable query. |
| M7 · Study mode | Generate viva questions, rubrics and source-linked revision tasks. | Complete a spoken session, repair one transcript and review a grade with its cited source. |
| M8 · Portfolio release | Package Developer Lab, reproducible setup, architecture diagram, attribution, evaluation report and short demo. | Reproduce the demo from a clean environment with shareable fixtures. Report limitations and measured results. |

**Further work after the core demo** includes a user-curated research canvas, source-backed Neo4j graph, document version comparisons, timestamped lecture search and generated audio discussions. Keep these independent of the core release.

## Evaluation and release criteria

Create a small versioned benchmark first. A starting target is 30 questions, five each for exact terms, paraphrases, figures, tables, handwriting and unanswerable queries. Include multi-document cases across groups. Separately label claim pairs for support, contradiction, incomparable contexts and uncertain OCR. Reserve unseen examples for final reporting.

| Area | Record |
|---|---|
| Retrieval | Recall@5 and reciprocal rank against labeled evidence. Compare V1 where runnable, dense, sparse, hybrid and hybrid with reranking. |
| Grounding | Correct document and page, proportion of supported claims, citation coverage and abstention on unanswerable questions. |
| Verification | Per-class precision and recall, false contradictions and unresolved OCR cases. Report sample counts. |
| Handwriting | Character error rate before correction and number of manual edits. |
| Voice | Time from end of speech to first audible answer, interruption delay and stale-turn events. |
| Operations | Median and p95 latency, peak VRAM, RAM, model versions, external requests and cost per session where available. |

Use the same document revisions, questions and candidate budgets for retrieval comparisons. Separate cold and warm runs. Report unavailable measurements as such. Include failed examples and distinguish inherited behavior from V2 improvements.

**Release blockers** include cross-workspace evidence, unapproved external calls in local mode, citations pointing to the wrong revision, stale audio after cancellation and fabricated benchmark results. Use mocked speech providers in automated tests. Keep secrets and private fixtures out of source control, traces and demo recordings.

## Suggested first instruction for SOL

> Read docs/RAGIFY-V2.md. Implement M0 and M1 in RAGIFY, keeping the Hisham reference directory and V1 data intact. Record baseline failures before fixing them. Demonstrate the two-PDF citation and deselection checks, then report changed files, tests, limitations and decisions needed for M2. Use local services or clearly labeled test doubles until cloud access is configured.
