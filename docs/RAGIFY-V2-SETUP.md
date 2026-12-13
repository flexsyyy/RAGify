# Run RAGIFY V2 locally

RAGIFY V2 runs a FastAPI service and a Next.js workspace. This profile is intended for a single user on loopback. It uses SQLite for the document library, evidence and cached embeddings. One backend worker serializes PDF processing and Ollama calls.

See the [architecture diagrams and workspace wireframes](diagrams/README.md) for the request flows, data model, and example screen states.

## Backend

From the repository root in PowerShell, using Python 3.12:

~~~powershell
python -m venv .ragify-v2/venv
.\.ragify-v2\venv\Scripts\python.exe -m pip install -r ragify_v2/requirements.txt
.\.ragify-v2\venv\Scripts\python.exe -m uvicorn ragify_v2.main:app --host 127.0.0.1 --port 8001
~~~

Start Ollama locally and pull `llama3.2` for generated answers and `nomic-embed-text` for semantic or hybrid retrieval. Before starting FastAPI, set `$env:RAGIFY_ANSWER_MODE = "passages"` to use keyword search and return original excerpts without Ollama. Semantic and hybrid modes still require the embedding model. The interface labels passage mode.

On the RTX 2060 Super in this workspace, Ollama already has Qwen 2.5 7B and BGE-M3. To use that pair, set these variables in the backend terminal before starting FastAPI:

~~~powershell
$env:RAGIFY_CHAT_MODEL = "qwen2.5:7b"
$env:RAGIFY_EMBED_MODEL = "bge-m3:latest"
Remove-Item Env:RAGIFY_ANSWER_MODE -ErrorAction SilentlyContinue
~~~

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

## Enable Smallest AI voice

Set `SMALLEST_API_KEY` in the same terminal that starts FastAPI. This PowerShell example reads the key without displaying it or putting it in the command history:

~~~powershell
$ragifyVoiceSecret = Read-Host "Smallest AI API key" -AsSecureString
$env:SMALLEST_API_KEY = [System.Net.NetworkCredential]::new("", $ragifyVoiceSecret).Password
Remove-Variable ragifyVoiceSecret
.\.ragify-v2\venv\Scripts\python.exe -m uvicorn ragify_v2.main:app --host 127.0.0.1 --port 8001
~~~

Optional backend settings are `SMALLEST_STT_LANGUAGE` (default `en`) and `SMALLEST_VOICE_ID` (default `meher`). Voice is off until the backend has a key.

In the workspace, click the microphone to start recording, then click stop to transcribe. Review or edit the transcript before sending the question. On an answer, click **Read aloud** to synthesize audio. If the browser blocks autoplay, press Play in the audio control. Loading a new answer or changing selected documents clears pending voice actions and stops playback.

The browser sends up to 30 seconds of microphone audio to the backend for [Smallest Pulse transcription](https://docs.smallest.ai/models/speech-to-text/pre-recorded/quickstart). **Read aloud** sends up to 4,000 characters of the answer to [Smallest Lightning synthesis](https://docs.smallest.ai/api-reference/models/text-to-speech/synthesize-speech). RAGIFY holds audio in memory for the request and playback. Voice uses request/response calls. Continuous conversation, streaming playback and automatic interruption detection remain future work.

## Verify with two PDFs

Use a PDF about copper and a second PDF whose page two contains a unique term such as “The cobalt specimen is stored in cabinet seven.” Upload both. Select them, ask “Where is cobalt?” using Keyword, then open the citation. It should highlight the passage on the second PDF's page two. Deselect that PDF and repeat the question. Developer Lab shows which mode ran and how many candidates it produced.

For automated checks, run `python -m unittest discover -s ragify_v2/tests -v` from the root with the V2 environment active. The tests create their own PDFs and use an isolated database and deterministic test provider. They cover rotated citation geometry, figure coordinates, table units, scoped retrieval, deduplication, deletion and a failed Ollama connection.

The production build and a localhost HTTP smoke test passed for both workspace URLs. The smoke test uploaded two PDFs through the Next.js proxy, returned the second PDF's page-two citation and rendered page image, then confirmed abstention when that PDF was excluded. Browser click-through is pending. The smoke test used extracted passages and a separate database.

## Implementation status

| Area | Status |
|---|---|
| Baseline | RTX 2060 Super with 8192 MiB VRAM. Python 3.12.4 and Node 22.16.0. The original backend failed on the missing `langchain_community` dependency. The original nested frontend references a missing API client. Ollama was unavailable during the initial session and reachable during follow-up testing. |
| Local workspace | Upload and deduplication, job status, document selection, text and page previews, citation highlights, deletion and explicit provider errors. |
| Multimodal extraction | Native text, detected table rows and captioned embedded figures. A figure matches by caption text. Scanned handwriting OCR, OCR corrections and image embeddings are pending. |
| Retrieval | Scoped BM25, Ollama embeddings, three modes and reciprocal rank fusion. The live two-PDF test returned the correct answer and page-two citation in keyword and hybrid modes using Qwen 2.5 7B and BGE-M3. Cross-encoder reranking and larger benchmarks are pending. |
| Architecture | SQLite and a small in-process search path support the first local milestones without a Docker engine. Qdrant and PostgreSQL adapters, multiple authenticated workspaces and larger-corpus indexing are pending. |
| Voice | Start/stop capture, editable transcript, explicit read-aloud and cancellation. Provider request and failure handling tested with mock responses. Live credentials and browser microphone playback still need verification. |
| Later milestones | Claim verification, routed follow-ups, continuous voice conversations and mock viva remain in the roadmap. |

The full roadmap is in [RAGIFY-V2.md](RAGIFY-V2.md). The [third-party notices](../THIRD_PARTY_NOTICES.md) document the adapted retrieval logic.
