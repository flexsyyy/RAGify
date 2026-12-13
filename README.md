# 🚀 RAGify - Advanced Document Processing & Question Answering System

RAGIFY V2 is a local workspace for asking questions across selected PDFs. Upload documents, run keyword or semantic retrieval, and open citations directly on the source page. Developer Lab shows the retrieval trace. Optional Smallest AI voice adds recorded questions and read-aloud answers.

[Run locally](#run-locally) · [Diagrams and wireframes](docs/diagrams/README.md)

![RAGIFY V2 overview showing PDF upload, scoped search, source inspection, and a page-two citation](docs/diagrams/project-overview.png)

## V2 architecture

Next.js proxies workspace requests to FastAPI. SQLite stores PDFs and evidence. Ollama handles local generation and embedding. The optional voice endpoints call Smallest AI to transcribe a recording or read an answer aloud.

![System architecture showing Next.js, FastAPI, SQLite, and Ollama on the local machine, with Smallest AI outside that boundary](docs/diagrams/system-architecture.png)

## Run locally

Start Docker Desktop with Linux containers and Ollama on the host. Pull any missing models, then run Compose from the repository root.

```sh
ollama pull qwen2.5:7b
ollama pull bge-m3:latest
ollama pull gemma3:4b
docker compose up -d --build --wait
```

Open [the Docker workspace](http://127.0.0.1:3001). The API reaches Ollama through `host.docker.internal:11434`. Compose stores the library in its own named volume. Run `docker compose down` to stop the services and keep the library.

Open a scan in the evidence viewer, choose **Transcribe** or **Describe**, review the result, and select **Confirm and index**. A saved reading is searchable and cites the whole page. **Compare** requires two to five selected PDFs and citations covering every selected document. Citation coverage does not establish factual accuracy.

To enable optional voice, supply `SMALLEST_API_KEY` in the environment before starting Compose. Recording sends audio to Smallest AI for transcription. Read aloud sends answer text for synthesis.

Run the offline suite with `docker compose exec -T api python -m unittest discover -s ragify_v2/tests -v`. The tests generate PDFs and use temporary storage and mocked model providers.

For a live check in PowerShell, run the following command with Ollama running. It uploads two synthetic PDFs, transcribes a scan, saves the reviewed text, checks a hybrid comparison and its citations, then removes the test documents.

```powershell
Get-Content -Raw scripts/check_workspace.py | docker compose exec -T api python - http://web:3000
```

## Workspace wireframe

![Desktop RAGIFY workspace with the document library on the left, a cited answer in the center, and the highlighted source page on the right](docs/diagrams/wireframe-desktop.png)

Explore the [PDF ingestion flow](docs/diagrams/README.md#pdf-ingestion), [query flow](docs/diagrams/README.md#query-processing), [voice flow](docs/diagrams/README.md#voice), and [mobile wireframe](docs/diagrams/README.md#mobile-workspace) in the gallery.
