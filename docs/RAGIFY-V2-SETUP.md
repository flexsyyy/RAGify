# Run RAGIFY V2 locally

RAGIFY V2 runs a FastAPI service and a Next.js workspace. This profile is intended for a single user on loopback. It uses SQLite for the document library, evidence and cached embeddings. One backend worker serializes PDF processing and Ollama calls.

## Backend

From the repository root in PowerShell, using Python 3.12:

~~~powershell
python -m venv .ragify-v2/venv
.\.ragify-v2\venv\Scripts\python.exe -m pip install -r ragify_v2/requirements.txt
.\.ragify-v2\venv\Scripts\python.exe -m uvicorn ragify_v2.main:app --host 127.0.0.1 --port 8001
~~~

Start Ollama locally and pull `llama3.2` for generated answers and `nomic-embed-text` for semantic or hybrid retrieval. Before starting FastAPI, set `$env:RAGIFY_ANSWER_MODE = "passages"` to use keyword search and return original excerpts without Ollama. Semantic and hybrid modes still require the embedding model. The interface labels passage mode.

| Setting | Default |
|---|---|
| `RAGIFY_DATA_DIR` | `.ragify-v2` from the directory where FastAPI starts |
| `RAGIFY_OLLAMA_URL` | `http://127.0.0.1:11434` |
| `RAGIFY_CHAT_MODEL` | `llama3.2` |
| `RAGIFY_EMBED_MODEL` | `nomic-embed-text` |
| `RAGIFY_ANSWER_MODE` | Ollama generation |

The default data directory is separate from V1's Chroma index. Back up `workspace.sqlite3` using SQLite's backup facilities or with the backend stopped. Use a distinct directory for test imports.

## Frontend

In a second terminal:

~~~powershell
Set-Location ragify-frontend
npm.cmd ci
npm.cmd run dev -- --hostname 127.0.0.1
~~~

Open `http://127.0.0.1:3000`. Both `/` and `/app` lead to the workspace. If you use a different backend port, set `RAGIFY_BACKEND_URL` before launching Next.js. The Next.js proxy keeps browser requests on the frontend origin.

## Verify with two PDFs

Use a PDF about copper and a second PDF whose page two contains a unique term such as “The cobalt specimen is stored in cabinet seven.” Upload both. Select them, ask “Where is cobalt?” using Keyword, then open the citation. It should highlight the passage on the second PDF's page two. Deselect that PDF and repeat the question. Developer Lab shows which mode ran and how many candidates it produced.

For automated checks, run `python -m unittest discover -s ragify_v2/tests -v` from the root with the V2 environment active. The tests create their own PDFs and use an isolated database and deterministic test provider. They cover rotated citation geometry, figure coordinates, table units, scoped retrieval, deduplication, deletion and a failed Ollama connection.

The production build and a localhost HTTP smoke test passed for both workspace URLs. The smoke test uploaded two PDFs through the Next.js proxy, returned the second PDF's page-two citation and rendered page image, then confirmed abstention when that PDF was excluded. Browser click-through is pending. The smoke test used extracted passages and a separate database.

## Implementation status

| Area | Status |
|---|---|
| Baseline | RTX 2060 Super with 8192 MiB VRAM. Python 3.12.4 and Node 22.16.0. The original backend failed on the missing `langchain_community` dependency. The original nested frontend references a missing API client. Docker's engine and local Ollama were unavailable during verification. |
| Local workspace | Upload and deduplication, job status, document selection, text and page previews, citation highlights, deletion and explicit provider errors. |
| Multimodal extraction | Native text, detected table rows and captioned embedded figures. A figure matches by caption text. Scanned handwriting OCR, OCR corrections and image embeddings are pending. |
| Retrieval | Scoped BM25, Ollama embeddings, three modes and reciprocal rank fusion. Semantic and hybrid ranking were exercised with deterministic test vectors. Cross-encoder reranking and live model benchmarks are pending. |
| Architecture | SQLite and a small in-process search path support the first local milestones without a Docker engine. Qdrant and PostgreSQL adapters, multiple authenticated workspaces and larger-corpus indexing are pending. |
| Later milestones | Claim verification, routed follow-ups, Smallest AI voice and mock viva remain in the roadmap. |

The full roadmap is in [RAGIFY-V2.md](RAGIFY-V2.md). The [third-party notices](../THIRD_PARTY_NOTICES.md) document the adapted retrieval logic.
