"""Exercise the running Next.js proxy, FastAPI, and Ollama with synthetic PDFs."""

import sys
import time
from uuid import uuid4

import httpx
import pymupdf


def sample(scanned):
    with pymupdf.open() as source, pymupdf.open() as output:
        page = source.new_page(width=500, height=240)
        location = "seven" if scanned else "nine"
        page.insert_text((25, 100), f"Cobalt is in cabinet {location}.", fontsize=24)
        if scanned:
            output.new_page(width=500, height=240).insert_image(page.rect, pixmap=page.get_pixmap())
        else:
            output.insert_pdf(source)
        # Keep these fixtures distinct from any files in the user's library.
        output.set_metadata({"subject": uuid4().hex})
        return output.tobytes()


def check(web):
    assert "Ask your documents" in web.get("/").raise_for_status().text
    assert web.get("/api/ragify/health").raise_for_status().json()["answer_mode"] == "ollama"
    ids = []
    try:
        for scanned in (True, False):
            name = "scan.pdf" if scanned else "reference.pdf"
            item = web.post("/api/ragify/workspaces/local/documents",
                            files={"file": (name, sample(scanned))}).raise_for_status().json()
            ids.append(item["document_id"])
            for _ in range(60):
                job = web.get("/api/ragify/jobs/" + item["job_id"]).raise_for_status().json()
                if job["status"] in {"ready", "failed"}:
                    break
                time.sleep(.25)
            assert job["status"] == "ready", job
        page = "/api/ragify/documents/" + ids[0] + "/pages/1"
        assert web.get(page).raise_for_status().content.startswith(b"\x89PNG")
        draft = web.post(page + "/analyze?kind=transcript").raise_for_status().json()
        assert "seven" in draft["text"].lower(), draft
        print("Scan transcribed:", draft["text"], flush=True)
        web.put(page + "/review", json={
            **draft, "revision": 0, "kind": "transcript", "original": draft["text"],
        }).raise_for_status()
        result = web.post("/api/ragify/query", json={
            "document_ids": ids, "mode": "hybrid", "compare": True, "question": "Where is cobalt?",
        }).raise_for_status().json()
        print("Comparison:", result["answer"], flush=True)
        assert {row["document_id"] for row in result["evidence"]} == set(ids), result
        assert all(word in result["answer"].lower() for word in ("seven", "nine")), result
    finally:
        for document in ids:
            web.delete("/api/ragify/documents/" + document).raise_for_status()


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3001"
    with httpx.Client(base_url=base, timeout=155, trust_env=False) as client:
        check(client)
