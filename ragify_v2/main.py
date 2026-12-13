import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Literal
from uuid import uuid4

import pymupdf
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .extraction import extract, render_page
from .retrieval import Ollama, ProviderError, dense_rank, fuse, sparse_rank
from .store import Store
from .voice import SmallestVoice, voice_routes


WORKSPACE = "local"
MAX_UPLOAD = 25 * 1024 * 1024
logger = logging.getLogger(__name__)


class Query(BaseModel):
    workspace_id: str = WORKSPACE
    document_ids: list[str] = Field(max_length=100)
    question: str = Field(min_length=1, max_length=2000)
    mode: Literal["sparse", "dense", "hybrid"] = "sparse"
    compare: bool = False


class PageReview(BaseModel):
    revision: int = Field(ge=0)
    kind: Literal["transcript", "description"]
    original: str = Field(max_length=16000)
    text: str = Field(min_length=1, max_length=16000)
    model: str = Field(max_length=120)


def check_workspace(workspace):
    if workspace != WORKSPACE:
        raise HTTPException(404, "Workspace not found.")


def create_app(path: Path, provider: Ollama, passages_only: bool = False,
               voice: SmallestVoice | None = None):
    store = Store(path)
    pdf_operations = Lock()

    @asynccontextmanager
    async def lifespan(_):
        store.initialize()
        yield

    app = FastAPI(title="RAGIFY V2", lifespan=lifespan)
    speech = voice if voice is not None else SmallestVoice("")
    app.include_router(voice_routes(speech))

    def index(job, pdf):
        with pdf_operations:
            store.set_status(job, "extracting")
            try:
                pages, evidence = extract(pdf)
                store.set_status(job, "indexing")
                store.finish(job, pages, evidence)
            except (ValueError, pymupdf.FileDataError):
                store.set_status(job, "failed", "The PDF could not be opened. Check the file and try again.")
            except Exception:
                logger.exception("Ingestion job failed")
                store.set_status(job, "failed", "Extraction failed. Upload the PDF again to retry.")

    @app.get("/v2/health")
    def health():
        return {
            "status": "ready",
            "answer_mode": "passages" if passages_only else "ollama",
            "voice_enabled": speech.enabled,
            "vision_model": provider.vision_model,
        }

    @app.get("/v2/workspaces/{workspace}/documents")
    def documents(workspace: str):
        check_workspace(workspace)
        return store.documents(workspace)

    @app.post("/v2/workspaces/{workspace}/documents", status_code=202)
    def upload(workspace: str, background: BackgroundTasks, file: UploadFile = File(...)):
        check_workspace(workspace)
        pdf = file.file.read(MAX_UPLOAD + 1)
        name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        if len(pdf) > MAX_UPLOAD:
            raise HTTPException(413, "PDFs must be 25 MB or smaller.")
        if not name.lower().endswith(".pdf") or b"%PDF-" not in pdf[:1024]:
            raise HTTPException(415, "Choose a valid PDF file.")
        document, job, created = store.upload(workspace, name[:240], pdf)
        if created:
            background.add_task(index, job, pdf)
        return {"document_id": document, "job_id": job}

    @app.get("/v2/jobs/{job}")
    def job_status(job: str):
        row = store.job(WORKSPACE, job)
        if not row:
            raise HTTPException(404, "Job not found.")
        return dict(row)

    @app.get("/v2/documents/{document}/pages/{page}")
    def preview(document: str, page: int):
        row = store.pdf(WORKSPACE, document)
        if not row or not row["pages"] or not 1 <= page <= row["pages"]:
            raise HTTPException(404, "Page not found.")
        with pdf_operations:
            png = render_page(row["pdf"], page)
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})

    @app.get("/v2/documents/{document}/pages/{page}/review")
    def review(document: str, page: int):
        current = store.review(WORKSPACE, document, page)
        if not current:
            raise HTTPException(404, "Page not found.")
        return dict(current)

    @app.post("/v2/documents/{document}/pages/{page}/analyze")
    def analyze(document: str, page: int, kind: Literal["transcript", "description"]):
        image = preview(document, page)
        try:
            return {"text": provider.read_page(image.body, kind), "model": provider.vision_model}
        except ProviderError as exc:
            raise HTTPException(503, str(exc)) from exc

    @app.put("/v2/documents/{document}/pages/{page}/review")
    def confirm(document: str, page: int, edit: PageReview):
        if not edit.text.strip():
            raise HTTPException(422, "Enter page text before confirming.")
        revision = store.save_review(WORKSPACE, document, page, edit.revision, edit.kind,
                                     edit.original, edit.text.strip(), edit.model)
        if revision is None:
            raise HTTPException(409, "Page changed or removed. Reopen the page before editing.")
        return {"revision": revision}

    @app.delete("/v2/documents/{document}", status_code=204)
    def delete(document: str):
        if not store.delete(WORKSPACE, document):
            raise HTTPException(404, "Document not found.")
        return Response(status_code=204)

    @app.post("/v2/query")
    def query(request: Query):
        check_workspace(request.workspace_id)
        question = request.question.strip()
        if not question:
            raise HTTPException(422, "Enter a question.")
        started = perf_counter()
        selected = list(dict.fromkeys(request.document_ids))
        if request.compare and not 2 <= len(selected) <= 5:
            raise HTTPException(422, "Select two to five documents to compare.")
        model = provider.embedding_model if request.mode != "sparse" else None
        rows = store.evidence(WORKSPACE, request.document_ids, model)
        trace = {"id": uuid4().hex, "mode": request.mode, "regions_considered": len(rows),
                 "model": "Extracted passages" if passages_only else provider.chat_model}
        try:
            sparse = sparse_rank(question, rows)[:20] if request.mode != "dense" else []
            semantic = dense_rank(question, rows, store, provider) if model else []
            dense = semantic[:20]
            ranked = (fuse([sparse, dense]) if request.mode == "hybrid" else sparse or dense)[:5]
            if request.compare:
                ranked = []
                for document in selected:
                    group = [row for row in rows if row["document_id"] == document]
                    keywords = sparse_rank(question, group)[:20] if request.mode != "dense" else []
                    vectors = [hit for hit in semantic if hit[0]["document_id"] == document][:20] if model else []
                    hits = fuse([keywords, vectors]) if request.mode == "hybrid" else keywords or vectors
                    ranked.extend(hits[:1])
                trace["matched_documents"] = len(ranked)
            evidence = [
                {key: value for key, value in row.items() if key != "vector"} | {"score": score}
                for row, score in ranked
            ]
            trace.update(sparse_candidates=len(sparse), dense_candidates=len(dense),
                         retrieval_ms=round((perf_counter() - started) * 1000, 1))
            claims = []
            if evidence and (not request.compare or len(evidence) == len(selected)):
                if passages_only:
                    claims = [{"text": item["text"], "sources": [item["evidence_id"]]}
                              for item in (evidence if request.compare else evidence[:1])]
                else:
                    prompt = ("Compare the supplied documents on this question. Cite each document "
                              "you discuss and explain differences only when supported. " + question
                              if request.compare else question)
                    claims = provider.answer(prompt, evidence)
        except ProviderError as exc:
            raise HTTPException(503, str(exc)) from exc
        # A document deleted while the model was running cannot appear in the response.
        current = store.current_ids([row["evidence_id"] for row in evidence])
        evidence = [row for row in evidence if row["evidence_id"] in current]
        available = {row["evidence_id"] for row in evidence}
        claims = [claim for claim in claims if set(claim["sources"]) <= available]
        cited = {source for claim in claims for source in claim["sources"]}
        if request.compare and len(cited) != len(selected):
            cited.clear()
            claims = []
        trace["total_ms"] = round((perf_counter() - started) * 1000, 1)
        return {
            "status": "answered" if claims else "insufficient_evidence",
            "answer": "\n\n".join(claim["text"] for claim in claims) or (
                "Select at least one indexed document." if not request.document_ids
                else "I couldn't support a comparison across all selected documents." if request.compare
                else "I couldn't find evidence that answers this question in the selected documents."
            ),
            "claims": claims,
            "evidence": [row for row in evidence if row["evidence_id"] in cited],
            "trace": trace,
        }

    return app


app = create_app(
    Path(os.getenv("RAGIFY_DATA_DIR", ".ragify-v2")) / "workspace.sqlite3",
    Ollama(
        os.getenv("RAGIFY_OLLAMA_URL", "http://127.0.0.1:11434"),
        os.getenv("RAGIFY_CHAT_MODEL", "qwen2.5:7b"),
        os.getenv("RAGIFY_EMBED_MODEL", "bge-m3:latest"),
        os.getenv("RAGIFY_VISION_MODEL", "gemma3:4b"),
    ),
    passages_only=os.getenv("RAGIFY_ANSWER_MODE") == "passages",
    voice=SmallestVoice(
        os.getenv("SMALLEST_API_KEY", ""),
        os.getenv("SMALLEST_VOICE_ID", "meher"),
        os.getenv("SMALLEST_STT_LANGUAGE", "en"),
    ),
)
