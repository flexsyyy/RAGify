# 🚀 RAGify - Advanced Document Processing & Question Answering System

RAGIFY V2 is a local workspace for asking questions across selected PDFs. Upload documents, run keyword or semantic retrieval, and open citations directly on the source page. Developer Lab shows the retrieval trace. Optional Smallest AI voice adds recorded questions and read-aloud answers.

[Run RAGIFY V2](docs/RAGIFY-V2-SETUP.md) · [Diagrams and wireframes](docs/diagrams/README.md) · [V2 roadmap](docs/RAGIFY-V2.md)

![RAGIFY V2 overview showing PDF upload, scoped search, source inspection, and a page-two citation](docs/diagrams/project-overview.png)

## V2 architecture

Next.js proxies workspace requests to FastAPI. SQLite stores PDFs and evidence. Ollama handles local generation and embedding. The optional voice endpoints call Smallest AI to transcribe a recording or read an answer aloud.

![System architecture showing Next.js, FastAPI, SQLite, and Ollama on the local machine, with Smallest AI outside that boundary](docs/diagrams/system-architecture.png)

## Workspace wireframe

![Desktop RAGIFY workspace with the document library on the left, a cited answer in the center, and the highlighted source page on the right](docs/diagrams/wireframe-desktop.png)

Explore the [PDF ingestion flow](docs/diagrams/README.md#pdf-ingestion), [query flow](docs/diagrams/README.md#query-processing), [voice flow](docs/diagrams/README.md#voice), and [mobile wireframe](docs/diagrams/README.md#mobile-workspace) in the gallery.
