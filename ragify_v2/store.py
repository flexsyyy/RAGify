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
                CREATE INDEX IF NOT EXISTS region_page ON regions(document_id, page);
                CREATE TABLE IF NOT EXISTS page_reviews (
                    document_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
                    page INTEGER NOT NULL, revision INTEGER NOT NULL,
                    kind TEXT NOT NULL, original TEXT NOT NULL, text TEXT NOT NULL,
                    model TEXT NOT NULL, region_id TEXT UNIQUE,
                    PRIMARY KEY(document_id, page, revision)
                );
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
                SELECT id, name, status, pages, error, job AS job_id,
                       pages - (SELECT COUNT(DISTINCT page) FROM regions
                                WHERE document_id=documents.id) AS unread_pages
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

    def review(self, workspace, document, page):
        with self.connect() as db:
            return db.execute("""
                SELECT r.revision, r.original, r.text, r.kind, r.model, r.region_id,
                       EXISTS(SELECT 1 FROM regions WHERE document_id=d.id AND page=?) AS searchable
                FROM documents d LEFT JOIN page_reviews r ON d.id=r.document_id AND r.page=?
                WHERE d.workspace=? AND d.id=? AND d.status='ready' AND ? BETWEEN 1 AND d.pages
                ORDER BY r.revision DESC LIMIT 1
            """, (page, page, workspace, document, page)).fetchone()

    def save_review(self, workspace, document, page, expected, kind, original, text, model):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("""
                SELECT COALESCE(MAX(r.revision), 0) AS revision, d.id
                FROM documents d LEFT JOIN page_reviews r ON d.id=r.document_id AND r.page=?
                WHERE d.workspace=? AND d.id=? AND d.status='ready' AND ? BETWEEN 1 AND d.pages
                GROUP BY d.id
            """, (page, workspace, document, page)).fetchone()
            if not current or current["revision"] != expected:
                return None
            # Each edit gets a fresh ID. Cascading deletes invalidate old cached embeddings.
            db.execute("""
                DELETE FROM regions WHERE document_id=? AND page=? AND kind IN ('transcript','description')
            """, (document, page))
            # Split long reviews before embedding so a match near the end reaches generation.
            parts = []
            while len(text) > 1250:
                boundary = text.rfind(" ", 900, 1250)
                boundary = boundary if boundary > 0 else 1250
                parts.append(text[:boundary])
                text = text[boundary:]
            parts.append(text)
            region = uuid4().hex
            db.executemany("INSERT INTO regions VALUES (?, ?, ?, ?, ?, ?)", (
                (region if index == 0 else uuid4().hex, document, page, "[0,0,1,1]", part, kind)
                for index, part in enumerate(parts)
            ))
            db.execute("INSERT INTO page_reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (document, page, expected + 1, kind, original, "".join(parts), model, region))
            return expected + 1

    def current_ids(self, ids):
        with self.connect() as db:
            return {row[0] for row in db.execute(
                "SELECT id FROM regions WHERE id IN (SELECT value FROM json_each(?))",
                (json.dumps(ids),),
            )}

    def delete(self, workspace, document):
        with self.connect() as db:
            return db.execute(
                "DELETE FROM documents WHERE workspace=? AND id=?", (workspace, document)
            ).rowcount

    def evidence(self, workspace, selected, embedding_model=None):
        with self.connect() as db:
            rows = db.execute("""
                SELECT r.id AS evidence_id, r.document_id, r.page, r.bbox, r.text, r.kind,
                       d.name AS document_name, e.vector,
                       CASE WHEN r.kind IN ('transcript', 'description') THEN
                           (SELECT MAX(revision) FROM page_reviews
                            WHERE document_id=r.document_id AND page=r.page)
                       ELSE 1 END AS revision
                FROM regions r JOIN documents d ON d.id=r.document_id
                LEFT JOIN embeddings e ON r.id=e.region_id AND e.model=?
                WHERE d.workspace=? AND d.status='ready'
                    AND d.id IN (SELECT value FROM json_each(?))
            """, (embedding_model, workspace, json.dumps(selected)))
            return [
                {**dict(row), "bbox": json.loads(row["bbox"]),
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
