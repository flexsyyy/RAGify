import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


class Store:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, workspace TEXT NOT NULL, digest TEXT NOT NULL,
                    name TEXT NOT NULL, pdf BLOB NOT NULL, job TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL, pages INTEGER, error TEXT,
                    UNIQUE(workspace, digest)
                );
                CREATE TABLE IF NOT EXISTS regions (
                    id TEXT PRIMARY KEY, document_id TEXT NOT NULL
                        REFERENCES documents(id) ON DELETE CASCADE,
                    page INTEGER NOT NULL, bbox TEXT NOT NULL, text TEXT NOT NULL, kind TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS region_document ON regions(document_id);
                CREATE TABLE IF NOT EXISTS embeddings (
                    region_id TEXT REFERENCES regions(id) ON DELETE CASCADE,
                    model TEXT NOT NULL, vector TEXT NOT NULL,
                    PRIMARY KEY(region_id, model)
                );
            """)
            db.execute("""
                UPDATE documents SET status='failed', error='Ingestion stopped. Upload again to retry.'
                WHERE status IN ('queued', 'extracting', 'indexing')
            """)

    def upload(self, workspace, name, pdf):
        digest = hashlib.sha256(pdf).hexdigest()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""
                SELECT id, job, status FROM documents WHERE workspace=? AND digest=?
            """, (workspace, digest)).fetchone()
            if row and row["status"] != "failed":
                return row["id"], row["job"], False
            job = uuid4().hex
            if row:
                document = row["id"]
                db.execute("""
                    UPDATE documents SET job=?, status='queued', error=NULL WHERE id=?
                """, (job, document))
            else:
                document = uuid4().hex
                db.execute("""
                    INSERT INTO documents (id, workspace, digest, name, pdf, job, status)
                    VALUES (?, ?, ?, ?, ?, ?, 'queued')
                """, (document, workspace, digest, name, pdf, job))
            return document, job, True

    def set_status(self, job, status, error=None):
        with self.connect() as db:
            db.execute("UPDATE documents SET status=?, error=? WHERE job=?", (status, error, job))

    def finish(self, job, pages, regions):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id FROM documents WHERE job=?", (job,)).fetchone()
            if not row:
                return
            db.executemany("INSERT INTO regions VALUES (?, ?, ?, ?, ?, ?)", (
                (uuid4().hex, row["id"], r.page, json.dumps(r.bbox), r.text, r.kind) for r in regions
            ))
            db.execute("UPDATE documents SET status='ready', pages=? WHERE job=?", (pages, job))

    def documents(self, workspace):
        with self.connect() as db:
            return [dict(row) for row in db.execute("""
                SELECT id, name, status, pages, error, job AS job_id
                FROM documents WHERE workspace=? ORDER BY rowid DESC
            """, (workspace,))]

    def job(self, workspace, job):
        with self.connect() as db:
            return db.execute("""
                SELECT id AS document_id, job AS job_id, status, pages, error
                FROM documents WHERE workspace=? AND job=?
            """, (workspace, job)).fetchone()

    def pdf(self, workspace, document):
        with self.connect() as db:
            return db.execute("""
                SELECT pdf, pages FROM documents WHERE workspace=? AND id=?
            """, (workspace, document)).fetchone()

    def delete(self, workspace, document):
        with self.connect() as db:
            return db.execute(
                "DELETE FROM documents WHERE workspace=? AND id=?", (workspace, document)
            ).rowcount

    def evidence(self, workspace, selected, embedding_model=None):
        with self.connect() as db:
            rows = db.execute("""
                SELECT r.id AS evidence_id, r.document_id, r.page, r.bbox, r.text, r.kind,
                       d.name AS document_name, e.vector
                FROM regions r JOIN documents d ON d.id=r.document_id
                LEFT JOIN embeddings e ON r.id=e.region_id AND e.model=?
                WHERE d.workspace=? AND d.status='ready'
                    AND d.id IN (SELECT value FROM json_each(?))
            """, (embedding_model, workspace, json.dumps(selected)))
            return [
                {**dict(row), "bbox": json.loads(row["bbox"]), "revision": 1,
                 "vector": json.loads(row["vector"]) if row["vector"] else None}
                for row in rows
            ]

    def save_vectors(self, model, rows, vectors):
        with self.connect() as db:
            db.executemany("""
                INSERT OR IGNORE INTO embeddings
                SELECT ?, ?, ? WHERE EXISTS (SELECT 1 FROM regions WHERE id=?)
            """, (
                (row["evidence_id"], model, json.dumps(vector), row["evidence_id"])
                for row, vector in zip(rows, vectors)
            ))
