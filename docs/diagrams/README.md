# RAGIFY V2 diagrams and wireframes

[Quick start](../RAGIFY-V2-SETUP.md) · [Implementation roadmap](../RAGIFY-V2.md)

These diagrams describe the local V2 workspace. The wireframes illustrate example interface states. The proposed note-review screen is marked separately.

## System and data flows

| Diagram | What it shows |
|---|---|
| [Project overview](#project-overview) | The portfolio demo from PDF upload to a page-level citation |
| [System architecture](#system-architecture) | Local services, storage, and the optional cloud voice boundary |
| [PDF ingestion](#pdf-ingestion) | Upload, deduplication, region extraction and indexing |
| [Query processing](#query-processing) | Scoped ranking, answer generation and response outcomes |
| [Citation lifecycle](#citation-lifecycle) | How evidence IDs and bounding boxes open a source page |
| [Voice](#voice) | Recording, transcript review and read-aloud audio |
| [Data model](#data-model) | SQLite tables and relationships |

### Project overview

![Four steps from adding PDFs to inspecting retrieval, with the cabinet-seven answer and its cobalt PDF citation](project-overview.png)

### System architecture

![Next.js, FastAPI, Ollama, and SQLite inside a local-machine boundary, with optional Smallest AI voice outside it](system-architecture.png)

Next.js serves the UI and forwards `/api/ragify/*` to FastAPI. FastAPI runs one local workspace and queries only the selected ready documents. It calls a local Ollama server for generation and text embeddings. Voice can be enabled independently with a backend key. The app sends recorded audio for transcription and answer text for synthesis when the user requests either action.

### PDF ingestion

![Upload and hash a PDF, extract native text, table rows and captioned figures, then save regions and update job status](document-processing-flow.png)

An upload returns a document ID and a job ID. The frontend refreshes the document list to show progress. PyMuPDF extracts text regions, table rows and embedded figures with nearby captions. Bounding boxes are normalized to the displayed page. Semantic and hybrid queries compute missing text embeddings on demand. A figure can match through its caption, and table rows can match through their extracted text.

### Query processing

![Selected document regions go through keyword, semantic, or hybrid search and yield a cited answer, abstention, or provider error](query-processing-flow.png)

Keyword mode ranks with BM25. Semantic mode compares embeddings by cosine similarity. Hybrid mode merges those rankings with reciprocal rank fusion. The answer step receives up to five ranked regions. FastAPI validates the model’s source references and verifies that referenced documents are still ready before returning the citations. Developer Lab reports the selected mode, candidate counts and timings.

### Citation lifecycle

![A document ID and region link the uploaded PDF, cited claim, rendered page image, and browser highlight](end-to-end-pipeline.png)

The citation links to a document and one-based page number. The backend rasterizes the original page, and the client overlays the returned normalized rectangle. The two-PDF demo cites page 2 of `cobalt.pdf` and abstains when that PDF is excluded.

### Voice

![Microphone recording goes through Smallest Pulse to an editable transcript, and a cited answer can be synthesized by Smallest Lightning](voice-flow.png)

Voice uses short, explicit actions. The transcript returns to the question composer for review. Read aloud synthesizes up to 4,000 characters of the answer. Playback can be cleared, and a failed voice request leaves text chat available. Provider behavior has been checked with mocks. Live account and microphone testing remain pending. See the [voice setup](../RAGIFY-V2-SETUP.md#enable-smallest-ai-voice).

### Data model

![SQLite documents have many regions, and regions have cached embeddings keyed by region and model](data-model.png)

The `documents` row owns the source PDF and job status. Each region contains text, a type, page and bounding box. The embeddings cache uses a composite key for region ID and model. Removing the parent document also removes its regions and cached vectors.

## Workspace wireframes

### Desktop workspace

![Desktop wireframe with document checkboxes, a cobalt question and answer, and a highlighted source citation on page two](wireframe-desktop.png)

### Mobile workspace

![Three scroll positions of the mobile workspace showing the library, answer, and source page](wireframe-mobile.png)

### Voice and Developer Lab

![Answer with a read-aloud button, question composer with microphone controls, and a Developer Lab retrieval trace](wireframe-voice-and-lab.png)

### Proposed note review

![Proposed screen placing a handwriting transcription and a reference passage side by side with an OCR review prompt](wireframe-note-review.png)

The planned review workflow lets the user correct a transcription before comparing it with a reference. A confirmed finding could supply a viva question with a citation. The design is part of the [V2 roadmap](../RAGIFY-V2.md).

## Update the images

The PNGs are generated from [a Python drawing script](../../scripts/render_project_diagrams.py). From the repository root with Pillow installed:

~~~powershell
python scripts/render_project_diagrams.py
~~~

The renderer uses Segoe UI and Consolas on Windows, with a DejaVu fallback. To point it at a different DejaVu installation, set `RAGIFY_DIAGRAM_FONT_DIR` to the font directory. The generated PNGs sit alongside this page for direct GitHub rendering.

The gallery structure follows the visual documentation in [Hisham's multimodal-rag README](https://github.com/xHishamSaeedx/multimodal-rag#system-architecture). The diagrams and wireframes depict RAGIFY's own implementation and roadmap.
