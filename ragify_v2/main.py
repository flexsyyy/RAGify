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
        model = provider.embedding_model if request.mode != "sparse" else None
        rows = store.evidence(WORKSPACE, request.document_ids, model)
        trace = {"id": uuid4().hex, "mode": request.mode, "regions_considered": len(rows),
                 "model": "Extracted passages" if passages_only else provider.chat_model}
        try:
            sparse = sparse_rank(question, rows)[:20] if request.mode != "dense" else []
            dense = dense_rank(question, rows, store, provider)[:20] if model else []
            ranked = (fuse([sparse, dense]) if request.mode == "hybrid" else sparse or dense)[:5]
            evidence = [
                {key: value for key, value in row.items() if key != "vector"} | {"score": score}
                for row, score in ranked
            ]
            trace.update(sparse_candidates=len(sparse), dense_candidates=len(dense),
                         retrieval_ms=round((perf_counter() - started) * 1000, 1))
            claims = []
            if evidence:
                if passages_only:
                    claims = [{"text": evidence[0]["text"], "sources": [evidence[0]["evidence_id"]]}]
                else:
                    claims = provider.answer(question, evidence)
        except ProviderError as exc:
            raise HTTPException(503, str(exc)) from exc
        # A document deleted while the model was running cannot appear in the response.
        ready = {doc["id"] for doc in store.documents(WORKSPACE) if doc["status"] == "ready"}
        evidence = [row for row in evidence if row["document_id"] in ready]
        available = {row["evidence_id"] for row in evidence}
        claims = [claim for claim in claims if set(claim["sources"]) <= available]
        cited = {source for claim in claims for source in claim["sources"]}
        trace["total_ms"] = round((perf_counter() - started) * 1000, 1)
        return {
            "status": "answered" if claims else "insufficient_evidence",
            "answer": "\n\n".join(claim["text"] for claim in claims) or (
                "Select at least one indexed document." if not request.document_ids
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
        os.getenv("RAGIFY_CHAT_MODEL", "llama3.2"),
        os.getenv("RAGIFY_EMBED_MODEL", "nomic-embed-text"),
    ),
    passages_only=os.getenv("RAGIFY_ANSWER_MODE") == "passages",
    voice=SmallestVoice(
        os.getenv("SMALLEST_API_KEY", ""),
        os.getenv("SMALLEST_VOICE_ID", "meher"),
        os.getenv("SMALLEST_STT_LANGUAGE", "en"),
    ),
)
