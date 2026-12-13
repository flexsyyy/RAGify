import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import pymupdf
from fastapi.testclient import TestClient

from ragify_v2.extraction import extract
from ragify_v2.main import create_app
from ragify_v2.retrieval import Ollama, terms


def pdf(*pages, rotation=0):
    with pymupdf.open() as document:
        for text in pages:
            page = document.new_page()
            page.insert_text((72, 120), text)
            page.set_rotation(rotation)
        return document.tobytes()


class TestProvider(Ollama):
    def __init__(self):
        super().__init__("http://127.0.0.1:11434", "test-double", "test-embedding")
        self.embedded_batches = []

    def embed(self, texts):
        self.embedded_batches.append(texts)
        return [[1.0, 0.0] if "cobalt" in terms(text) else [0.0, 1.0] for text in texts]

    def answer(self, question, evidence):
        return [{"text": evidence[0]["text"], "sources": [evidence[0]["evidence_id"]]}]


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.provider = TestProvider()
        self.client = TestClient(create_app(Path(directory.name) / "index.db", self.provider))
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.__enter__()

    def upload(self, name, content):
        response = self.client.post("/v2/workspaces/local/documents", files={"file": (name, content)})
        self.assertEqual(response.status_code, 202, response.text)
        return response.json()

    def query(self, ids, mode="sparse"):
        return self.client.post("/v2/query", json={
            "document_ids": ids, "question": "Where is cobalt?", "mode": mode,
        })

    def test_second_document_citation_and_scope(self):
        first = self.upload("first.pdf", pdf("An introduction to copper."))
        second_pdf = pdf("A title page.", "The cobalt specimen is stored in cabinet seven.", rotation=90)
        second = self.upload("second.pdf", second_pdf)
        self.assertEqual(second, self.upload("duplicate.pdf", second_pdf))
        job = self.client.get("/v2/jobs/" + second["job_id"]).json()
        self.assertEqual((job["status"], job["pages"]), ("ready", 2))
        first_id, second_id = first["document_id"], second["document_id"]
        for mode in ("sparse", "dense", "hybrid"):
            with self.subTest(mode=mode):
                answer = self.query([first_id, second_id], mode).json()
                self.assertEqual(answer["status"], "answered")
                self.assertIn("cabinet seven", answer["answer"])
                citation, = answer["evidence"]
                self.assertEqual((citation["document_id"], citation["page"]), (second_id, 2))
        # Dense embeds regions with the question. Hybrid only embeds the question.
        self.assertEqual(len(self.provider.embedded_batches), 2)
        self.assertEqual(len(self.provider.embedded_batches[-1]), 1)
        x0, y0, x1, y1 = citation["bbox"]
        self.assertTrue(0 < x0 < x1 < 1 and 0 < y0 < y1 < 1)
        image = self.client.get("/v2/documents/" + second_id + "/pages/2")
        self.assertEqual(image.headers["content-type"], "image/png")
        page = pymupdf.Pixmap(image.content)
        region = [
            page.pixel(x, y)[0]
            for x in range(math.ceil(x0 * page.width), math.floor(x1 * page.width))
            for y in range(math.ceil(y0 * page.height), math.floor(y1 * page.height))
        ]
        self.assertLess(min(region), 80)
        self.assertEqual(self.query([first_id]).json()["status"], "insufficient_evidence")
        self.assertEqual(self.query([]).json()["evidence"], [])
        self.assertEqual(self.client.get("/v2/workspaces/foreign/documents").status_code, 404)
        self.assertEqual(self.client.delete("/v2/documents/" + second_id).status_code, 204)
        self.assertEqual(self.query([second_id]).json()["status"], "insufficient_evidence")
        self.assertEqual(self.client.get("/v2/documents/" + second_id + "/pages/2").status_code, 404)

    def test_review_requires_confirmation_and_guarded_revisions(self):
        with pymupdf.open() as document:
            document.new_page()
            item = self.upload("scan.pdf", document.tobytes())
        doc = item["document_id"]
        url = f"/v2/documents/{doc}/pages/1"
        self.assertFalse(self.client.get(url + "/review").json()["searchable"])
        with patch.object(self.provider, "read_page", return_value="Cobalt in cabinet eight"):
            draft = self.client.post(url + "/analyze?kind=transcript").json()
        self.assertEqual(self.query([doc]).json()["status"], "insufficient_evidence")
        edit = {**draft, "original": draft["text"], "kind": "transcript", "revision": 0,
                "text": "Introduction " * 150 + "Cobalt in cabinet seven"}
        self.assertEqual(self.client.put(url + "/review", json=edit).json()["revision"], 1)
        self.assertIn("cabinet seven", self.query([doc]).json()["answer"])
        self.assertEqual(self.client.put(url + "/review", json=edit).status_code, 409)
        edit.update(revision=1, text="Copper in cabinet seven")
        self.assertEqual(self.client.put(url + "/review", json=edit).json()["revision"], 2)
        self.assertEqual(self.query([doc]).json()["status"], "insufficient_evidence")
        self.assertEqual(self.client.get(url + "/review").json()["original"], draft["text"])
        self.client.delete("/v2/documents/" + doc)
        self.assertEqual(self.client.get(url + "/review").status_code, 404)

    def test_comparison_requires_coverage_of_all_selected_documents(self):
        ids = [self.upload(f"{n}.pdf", pdf(f"Cobalt in cabinet {n}"))["document_id"] for n in (7, 9)]
        payload = {"document_ids": ids, "question": "Where is cobalt?", "compare": True}
        # The fake provider normally cites only the first document.
        incomplete = self.client.post("/v2/query", json=payload).json()
        self.assertEqual(incomplete["status"], "insufficient_evidence")
        self.assertEqual(incomplete["evidence"], [])
        def cite_all(question, evidence):
            return [{"text": row["text"], "sources": [row["evidence_id"]]} for row in evidence]
        with patch.object(self.provider, "answer", side_effect=cite_all):
            complete = self.client.post("/v2/query", json=payload).json()
            self.assertEqual({row["document_id"] for row in complete["evidence"]}, set(ids))

    def test_provider_failure_is_distinct_from_empty_retrieval(self):
        item = self.upload("test.pdf", pdf("A cobalt specimen."))
        self.provider.answer = lambda question, evidence: Ollama.answer(self.provider, question, evidence)

        with patch.object(httpx.HTTPTransport, "handle_request",
                          side_effect=httpx.ConnectError("Ollama unavailable")):
            self.assertEqual(self.query([item["document_id"]]).status_code, 503)
            self.assertEqual(self.query([]).status_code, 200)

    def test_invalid_pdf_fails_without_exposing_a_path(self):
        item = self.upload("broken.pdf", b"%PDF-1.7\n")
        job = self.client.get("/v2/jobs/" + item["job_id"]).json()
        self.assertEqual(job["status"], "failed")
        self.assertIn("PDF", job["error"])

    def test_figure_region_and_table_units(self):
        with pymupdf.open() as document:
            page = document.new_page()
            pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 50, 40), False)
            pixels.clear_with(100)
            page.insert_image(pymupdf.Rect(72, 70, 172, 150), pixmap=pixels)
            page.insert_text((72, 166), "Figure 1: Experiment layout")
            for x in (72, 160, 255):
                page.draw_line((x, 220), (x, 280))
            for y in (220, 250, 280):
                page.draw_line((72, y), (255, y))
            for x, y, value in ((80, 240, "Sample"), (168, 240, "Mass (g)"),
                                (80, 270, "Cobalt"), (168, 270, "32")):
                page.insert_text((x, y), value)
            _, regions = extract(document.tobytes())
        figure, = [r for r in regions if r.kind == "figure"]
        self.assertIn("Experiment layout", figure.text)
        self.assertAlmostEqual(figure.bbox[1], 70 / 842, places=5)
        self.assertTrue(any("Mass (g): 32" in r.text for r in regions if r.kind == "table"))


if __name__ == "__main__":
    unittest.main()
