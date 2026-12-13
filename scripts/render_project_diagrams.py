"""Render the README diagrams and wireframes with Pillow."""

import os
from functools import lru_cache
from math import atan2, cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
PAPER = "#F5F8F2"
WHITE = "#FFFFFF"
INK = "#182C24"
MUTED = "#52655B"
LINE = "#C5D6CA"
GREEN = "#22644E"
MINT = "#DBEEE2"
SOFT = "#EDF4EE"
GOLD = "#F3E7C8"
DARK = "#18312A"
ON_DARK = "#E1EBE6"
ARROW = "#537D69"


@lru_cache
def font(size, bold=False, mono=False):
    windows = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
    configured = os.getenv("RAGIFY_DIAGRAM_FONT_DIR")
    if configured:
        file = "DejaVuSansMono.ttf" if mono else "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        return ImageFont.truetype(str(Path(configured) / file), size)
    file = "consola.ttf" if mono else "segoeuib.ttf" if bold else "segoeui.ttf"
    if (windows / file).exists():
        return ImageFont.truetype(str(windows / file), size)
    file = "DejaVuSansMono.ttf" if mono else "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(file, size)


class Board:
    def __init__(self, section, title, blurb, height):
        self.image = Image.new("RGB", (1440, height), PAPER)
        self.draw = ImageDraw.Draw(self.image)
        self.box((48, 39, 80, 71), fill=GREEN, stroke=None, radius=8)
        for left, bottom in ((55, 62), (62, 65), (69, 60)):
            self.draw.line((left, 48, left, bottom), fill=WHITE, width=2)
        self.text(94, 45, "RAGIFY V2  /  " + section, 16, GREEN, bold=True, mono=True)
        self.text(48, 87, title, 49, bold=True)
        self.wrap(50, 151, blurb, 1330, 22)
        self.draw.line((48, 198, 1392, 198), fill=LINE, width=2)

    def text(self, x, y, value, size=21, color=INK, bold=False, mono=False):
        self.draw.text((x, y), value, font=font(size, bold, mono), anchor="lt", fill=color)

    def wrap(self, x, y, value, width, size=19, color=MUTED, bold=False):
        current = ""
        for word in value.split():
            candidate = f"{current} {word}".strip()
            if current and self.draw.textlength(candidate, font=font(size, bold)) > width:
                self.text(x, y, current, size, color, bold)
                y += size + 8
                current = word
            else:
                current = candidate
        if current:
            self.text(x, y, current, size, color, bold)
            y += size + 8
        return y

    def box(self, bounds, fill=WHITE, stroke=LINE, radius=16):
        self.draw.rounded_rectangle(bounds, radius, fill=fill, outline=stroke, width=2)

    def card(self, x, y, w, h, title, body, fill=WHITE, kicker=None):
        self.box((x, y, x + w, y + h), fill)
        top = y + 19
        if kicker:
            self.text(x + 19, top, kicker, 15, GREEN, mono=True)
            top += 26
        self.text(x + 19, top, title, 24, bold=True)
        end = self.wrap(x + 19, top + 34, body, w - 38, 19)
        if end > y + h + 3:
            raise ValueError(f"Text exceeds the {title!r} card.")

    def arrow(self, *points, both=False, color=ARROW):
        self.draw.line(points, fill=color, width=3, joint="curve")
        for tail, head in [(points[-2], points[-1])] + ([(points[1], points[0])] if both else []):
            angle = atan2(head[1] - tail[1], head[0] - tail[0])
            wings = [(head[0] - 12 * cos(angle + a), head[1] - 12 * sin(angle + a))
                     for a in (-pi / 6, pi / 6)]
            self.draw.polygon([head, *wings], fill=color)

    def caption(self, value, top):
        self.text(49, top, value, 18, MUTED)

    def save(self, filename):
        folder = ROOT / "docs" / "diagrams"
        folder.mkdir(parents=True, exist_ok=True)
        self.image.save(folder / (filename + ".png"), optimize=True)


def system_architecture():
    b = Board("Architecture", "System architecture",
              "The local workspace handles documents, retrieval, generation, and evidence previews.", 802)
    b.box((48, 225, 1392, 615), SOFT)
    b.text(70, 249, "LOCAL MACHINE  /  LOOPBACK SERVICES", 17, GREEN, mono=True)
    b.card(72, 300, 380, 142, "Next.js workspace",
           "Library, composer, evidence viewer and Developer Lab.", kicker="PORT 3000")
    b.card(529, 300, 382, 142, "FastAPI",
           "Ingestion, scoped search, page renders and voice routes.", fill=MINT, kicker="PORT 8001")
    b.card(988, 300, 380, 142, "Ollama",
           "Local chat generation and text embeddings.", kicker="PORT 11434")
    b.arrow((452, 371), (529, 371), both=True)
    b.arrow((911, 371), (988, 371), both=True)
    b.card(529, 485, 382, 108, "SQLite",
           "Original PDFs, ingestion state, regions and cached embeddings.")
    b.arrow((720, 442), (720, 485), both=True)
    b.card(988, 665, 380, 109, "Smallest AI · optional",
           "Pulse transcribes a recording. Lightning returns spoken audio.", fill=GOLD)
    b.arrow((911, 412), (947, 412), (947, 716), (988, 716), both=True)
    b.text(73, 675, "Cloud boundary", 21, bold=True)
    b.wrap(73, 704, "Voice sends a recorded question or answer text after the corresponding user action.",
           674, 19)
    b.save("system-architecture")


def overview():
    b = Board("Project overview", "From PDF to page-level evidence",
              "A local research workspace for asking questions across a selected set of PDFs.", 661)
    stages = [
        ("UPLOAD", "Add your PDFs", "The library shows each document’s ingestion status."),
        ("SEARCH", "Ask a question", "Choose keyword, semantic, or hybrid retrieval."),
        ("INSPECT", "Open a citation", "The evidence viewer highlights the cited region."),
        ("COMPARE", "Review retrieval", "Developer Lab shows candidate counts and timing."),
    ]
    for index, (label, title, body) in enumerate(stages):
        x = 48 + index * 347
        b.card(x, 234, 302, 170, title, body, fill=MINT if index == 2 else WHITE, kicker=label)
        if index:
            b.arrow((x - 45, 320), (x, 320))
    b.box((48, 452, 1392, 610), DARK, stroke=None)
    b.text(72, 474, "TWO-PDF DEMO", 15, "#B3DEBF", mono=True)
    b.text(72, 508, "“Where is cobalt?”", 34, WHITE, bold=True)
    b.text(72, 562, "Cobalt is stored in cabinet seven.", 24, ON_DARK)
    b.box((1032, 501, 1355, 558), MINT, stroke=None, radius=12)
    b.text(1050, 519, "cobalt.pdf    /    Page 2", 21, GREEN, bold=True)
    b.save("project-overview")


def ingestion():
    b = Board("Document processing", "PDF ingestion and indexing",
              "An upload produces an opaque document ID and a job that the library can track.", 828)
    b.card(48, 232, 292, 153, "Upload PDF", "Validate size and type. Compute a content hash.", kicker="REQUEST")
    b.card(398, 232, 292, 153, "Store document",
           "Reuse a duplicate or queue a new job.", kicker="SQLITE")
    b.card(748, 232, 292, 153, "Open pages", "PyMuPDF reads the document and page geometry.", kicker="EXTRACTING")
    b.card(1098, 232, 294, 153, "Save evidence",
           "Store text, type, page and bounds.", kicker="INDEXING")
    for right in (340, 690):
        b.arrow((right, 306), (right + 58, 306))
    b.arrow((894, 385), (894, 414), (214, 414), (214, 452))
    b.arrow((694, 414), (694, 452))
    b.arrow((894, 414), (1174, 414), (1174, 452))
    b.card(48, 452, 332, 119, "Text regions", "Group nearby native text lines and retain their bounds.", MINT)
    b.card(528, 452, 332, 119, "Table rows", "Extract detected rows with headers and units.", MINT)
    b.card(1008, 452, 332, 119, "Captioned figures", "Match a nearby caption to its embedded image region.", MINT)
    b.arrow((214, 571), (214, 611), (1375, 611), (1375, 385))
    b.arrow((694, 571), (694, 611))
    b.arrow((1174, 571), (1174, 611))
    b.card(48, 653, 644, 112, "Library status",
           "Queued → extracting → indexing → ready. Invalid or interrupted ingestion can fail.")
    b.card(744, 653, 648, 112, "On the first semantic or hybrid query",
           "Embed the selected regions as needed and cache vectors by model.")
    b.caption("Scanned handwriting OCR and editable transcription are planned.", 788)
    b.save("document-processing-flow")


def query_flow():
    b = Board("Query processing", "Retrieve, answer, cite",
              "Document selection scopes the evidence pool before keyword or vector ranking.", 887)
    b.card(48, 230, 400, 112, "Question and selected PDFs", "The client sends document IDs and a retrieval mode.")
    b.arrow((448, 286), (520, 286))
    b.card(520, 230, 872, 112, "Load matching evidence",
           "FastAPI reads regions from ready, selected documents in the local workspace.")
    b.arrow((956, 342), (956, 364), (242, 364), (242, 397))
    b.arrow((720, 364), (720, 397))
    b.arrow((956, 364), (1198, 364), (1198, 397))
    modes = [
        ("Keyword", "BM25 ranks matches between question terms and evidence text."),
        ("Semantic", "Ollama embeddings rank regions using cosine similarity."),
        ("Hybrid", "Reciprocal rank fusion combines keyword and semantic candidates."),
    ]
    for x, (title, body) in zip((48, 526, 1004), modes):
        b.card(x, 397, 388, 117, title, body, MINT)
    b.arrow((242, 514), (242, 545), (720, 545), (720, 578))
    b.arrow((720, 514), (720, 545))
    b.arrow((1198, 514), (1198, 545), (720, 545))
    b.card(247, 578, 946, 102, "Send up to five results to the answer step",
           "With evidence available, Ollama returns cited claims. Passage mode returns an excerpt.")
    b.arrow((720, 680), (720, 701), (263, 701), (263, 734))
    b.arrow((720, 701), (720, 734))
    b.arrow((720, 701), (1177, 701), (1177, 734))
    b.card(48, 734, 430, 115, "Answer and evidence",
           "Validated source IDs link to the page preview and highlight.", MINT)
    b.card(505, 734, 430, 115, "Insufficient evidence",
           "An empty selection, no matches or an empty claim list can lead to abstention.")
    b.card(962, 734, 430, 115, "Provider error",
           "Embedding and generation failures are shown as errors in the workspace.", GOLD)
    b.save("query-processing-flow")


def evidence_lifecycle():
    b = Board("End to end", "Follow a citation back to its source",
              "The same document ID and region geometry connect the original upload to the highlighted preview.", 668)
    items = [
        ("A", "Uploaded PDF", "The original bytes and job state live with the document ID."),
        ("B", "Page region", "Evidence retains its excerpt, one-based page and normalized bounding box."),
        ("C", "Answer citation", "A cited claim carries evidence IDs scoped to the submitted documents."),
        ("D", "Evidence viewer", "Next.js requests a rendered page and overlays the cited bounding box."),
    ]
    for index, (letter, title, body) in enumerate(items):
        x = 48 + index * 347
        b.card(x, 234, 302, 173, title, body, fill=MINT if index == 3 else WHITE, kicker=letter)
        if index:
            b.arrow((x - 45, 319), (x, 319))
    b.box((48, 447, 1392, 607), SOFT)
    b.text(72, 471, "Example route", 21, bold=True)
    b.text(72, 511, "GET /v2/documents/{document_id}/pages/2", 22, GREEN, mono=True)
    b.text(72, 558, "The preview is a PNG. The browser positions the highlight using the stored region box.", 20, MUTED)
    b.save("end-to-end-pipeline")


def voice_flow():
    b = Board("Voice", "A spoken question, an editable transcript",
              "Optional Smallest AI calls use backend credentials. Retrieval and answer generation run locally.", 793)
    b.text(48, 227, "SPEECH TO TEXT", 17, GREEN, mono=True)
    b.text(48, 466, "TEXT TO SPEECH", 17, GREEN, mono=True)
    rows = [
        (266, [("Record", "Start and stop a microphone recording in the workspace."),
               ("Transcribe", "FastAPI sends bounded WAV audio to Smallest Pulse."),
               ("Review transcript", "Edit the transcribed question in the composer."),
               ("Ask", "Submit the question to the local retrieval flow.")]),
        (505, [("Read aloud", "Select Read aloud on an answer with citations."),
               ("Synthesize", "FastAPI sends answer text to Smallest Lightning."),
               ("Play audio", "The response returns as MP3 in the answer area."),
               ("Stop or clear", "Cancel the request or clear audio and return to text.")]),
    ]
    for top, steps in rows:
        for index, (title, body) in enumerate(steps):
            x = 48 + 347 * index
            b.card(x, top, 302, 143, title, body, GOLD if index == 1 else WHITE)
            if index:
                b.arrow((x - 45, top + 71), (x, top + 71))
    b.caption("Voice step inputs are held in memory by RAGIFY. Text chat remains available if a voice request fails.", 702)
    b.caption("The current workflow uses explicit turns. Continuous conversation and live streaming are planned.", 738)
    b.save("voice-flow")


def data_model():
    b = Board("Storage", "Documents, regions, embeddings",
              "SQLite persists the uploaded PDF, its evidence metadata and cached text embeddings.", 640)
    specs = [
        (48, "documents", ["id  ·  primary key", "workspace + digest  ·  unique", "name, pdf, job", "status, pages, error"]),
        (526, "regions", ["id  ·  primary key", "document_id  ·  foreign key", "page, bbox", "text, kind"]),
        (1004, "embeddings", ["region_id  ·  foreign key", "region_id + model  ·  key", "model", "vector"]),
    ]
    for x, title, fields in specs:
        b.box((x, 237, x + 388, 526), WHITE)
        b.box((x + 12, 249, x + 376, 305), MINT, stroke=None, radius=10)
        b.text(x + 28, 266, title, 24, GREEN, mono=True)
        for index, field in enumerate(fields):
            y = 330 + 44 * index
            b.text(x + 28, y, field, 19, INK)
            if index < len(fields) - 1:
                b.draw.line((x + 27, y + 30, x + 360, y + 30), fill=LINE)
    for left in (436, 914):
        b.text(left + 14, 347, "1 : N", 18, GREEN, mono=True)
        b.arrow((left, 382), (left + 90, 382))
    b.caption("Deleting a document cascades to its regions and cached vectors. Job status is stored on the document row.", 563)
    b.save("data-model")


def document_row(b, x, y, w, title, metadata):
    b.box((x, y, x + w, y + 60), "#253D33", "#526E60", radius=8)
    b.box((x + 11, y + 18, x + 29, y + 36), "#BCE6C9", None, 4)
    b.draw.line((x + 15, y + 27, x + 19, y + 31, x + 25, y + 23), fill=DARK, width=2)
    b.text(x + 40, y + 10, title, 17, WHITE, bold=True)
    b.text(x + 40, y + 34, metadata, 14, ON_DARK)


def source_chip(b, x, y, w):
    b.box((x, y, x + w, y + 59), WHITE, LINE, 8)
    b.box((x + 12, y + 13, x + 43, y + 44), MINT, None, 6)
    b.text(x + 23, y + 20, "1", 15, GREEN, bold=True)
    b.text(x + 54, y + 10, "cobalt.pdf", 17, bold=True)
    b.text(x + 54, y + 33, "Page 2  ·  Passage", 14, MUTED)


def pdf_preview(b, x, y, w, h):
    b.box((x, y, x + w, y + h), WHITE, LINE, 4)
    inset = max(18, w // 10)
    b.text(x + inset, y + 20, "Specimen inventory", 17, INK, bold=True)
    for offset, fraction in ((64, .61), (78, .75), (92, .58), (165, .69), (179, .52)):
        b.box((x + inset, y + offset, x + int(w * fraction), y + offset + 4), "#E3EAE4", None, 2)
    b.box((x + inset - 6, y + 109, x + w - inset + 6, y + 149), GOLD, "#D5B76D", 4)
    b.text(x + inset, y + 118, "The cobalt specimen is", 13, INK)
    b.text(x + inset, y + 133, "stored in cabinet seven.", 13, INK)


def desktop_wireframe():
    b = Board("Desktop wireframe", "Research workspace",
              "Example state after a user asks a question and opens a citation.", 881)
    b.box((48, 233, 1392, 805), WHITE, LINE, 17)
    b.box((49, 234, 306, 804), DARK, None, 15)
    b.draw.rectangle((281, 234, 306, 804), fill=DARK)
    b.text(69, 259, "RAGIFY", 21, WHITE, bold=True, mono=True)
    b.draw.line((69, 297, 282, 297), fill="#567468")
    b.text(69, 321, "Library", 22, WHITE, bold=True)
    b.box((69, 363, 284, 436), "#29483A", "#719682", 9)
    b.text(87, 377, "+ Upload PDFs", 19, ON_DARK, bold=True)
    b.text(88, 406, "Drop files here", 15, ON_DARK)
    document_row(b, 69, 454, 215, "cobalt.pdf", "2 pages")
    document_row(b, 69, 525, 215, "copper.pdf", "1 page")
    b.text(70, 768, "●  Local workspace", 15, ON_DARK)
    b.text(330, 258, "Research workspace", 20, bold=True)
    b.box((1199, 249, 1373, 290), SOFT, LINE, 8)
    b.text(1214, 261, "Developer Lab", 16, GREEN, bold=True)
    b.draw.line((307, 304, 1391, 304), fill=LINE, width=2)
    b.draw.rectangle((930, 306, 1390, 788), fill=SOFT)
    b.draw.line((930, 305, 930, 803), fill=LINE, width=2)
    b.text(335, 335, "Where is cobalt?", 37, bold=True)
    b.text(336, 404, "Cobalt is stored in cabinet seven.", 21)
    b.box((650, 400, 678, 429), MINT, LINE, 6)
    b.text(659, 406, "1", 15, GREEN, bold=True)
    b.text(336, 480, "Sources", 20, bold=True)
    source_chip(b, 335, 519, 565)
    b.box((335, 681, 900, 775), WHITE, LINE, 11)
    b.text(353, 695, "Ask about your selected PDFs…", 17, MUTED)
    b.text(353, 742, "2 selected  ·  Ollama", 14, MUTED)
    b.box((735, 727, 843, 760), SOFT, LINE, 6)
    b.text(752, 735, "Hybrid", 14, GREEN)
    b.draw.line((807, 741, 811, 745, 815, 741), fill=GREEN, width=2)
    b.box((852, 727, 886, 760), GREEN, None, 6)
    b.text(863, 733, "↑", 19, WHITE)
    b.text(951, 328, "Evidence viewer", 21, bold=True)
    b.text(951, 367, "cobalt.pdf", 17, bold=True)
    b.text(951, 395, "‹     Page 2 of 2     ›", 15, MUTED)
    pdf_preview(b, 989, 431, 344, 298)
    b.text(951, 751, "Cited passage highlighted on the source page.", 16, MUTED)
    b.caption("Workspace panels from left to right · Library, answer and composer, evidence or Developer Lab.", 830)
    b.save("wireframe-desktop")


def mobile_wireframe():
    b = Board("Mobile wireframe", "The workspace in a single column",
              "On a narrow screen, the library, answer and evidence appear in the same scrolling layout.", 870)
    for x, label in ((117, "Library"), (561, "Answer"), (1005, "Evidence")):
        b.text(x + 12, 225, label, 22, bold=True)
        b.box((x, 266, x + 318, 784), DARK, None, 24)
        b.box((x + 7, 273, x + 311, 777), WHITE, None, 19)
    x = 117
    b.box((x + 8, 274, x + 310, 648), DARK, None, 18)
    b.draw.rectangle((x + 8, 600, x + 310, 647), fill=DARK)
    b.text(x + 26, 303, "RAGIFY", 19, WHITE, bold=True, mono=True)
    b.text(x + 26, 355, "Library", 20, WHITE, bold=True)
    b.box((x + 26, 388, x + 292, 457), "#29483A", "#719682", 8)
    b.text(x + 41, 403, "+ Upload PDFs", 18, ON_DARK, bold=True)
    b.text(x + 41, 429, "Drop files here", 14, ON_DARK)
    document_row(b, x + 26, 474, 266, "cobalt.pdf", "2 pages")
    document_row(b, x + 26, 544, 266, "copper.pdf", "1 page")
    b.text(x + 26, 621, "●  Local workspace", 14, ON_DARK)
    b.text(x + 26, 675, "Research workspace", 17, bold=True)
    b.text(x + 26, 723, "Where is cobalt?", 23, bold=True)
    x = 561
    b.text(x + 25, 299, "Research workspace", 18, bold=True)
    b.text(x + 25, 346, "Where is cobalt?", 27, bold=True)
    b.wrap(x + 25, 393, "Cobalt is stored in cabinet seven. [1]", 257, 19, INK)
    b.text(x + 25, 478, "Sources", 18, bold=True)
    source_chip(b, x + 25, 512, 268)
    b.box((x + 25, 620, x + 293, 739), SOFT, LINE, 10)
    b.text(x + 38, 635, "Ask about your selected PDFs…", 14, MUTED)
    b.text(x + 38, 698, "2 selected", 13, MUTED)
    b.text(x + 158, 698, "Hybrid", 13, GREEN, bold=True)
    b.draw.line((x + 208, 704, x + 212, 708, x + 216, 704), fill=GREEN, width=2)
    b.box((x + 245, 689, x + 277, 722), GREEN, None, 7)
    b.text(x + 255, 695, "↑", 18, WHITE)
    x = 1005
    b.text(x + 25, 300, "Evidence viewer", 20, bold=True)
    b.text(x + 25, 341, "cobalt.pdf", 16, bold=True)
    b.text(x + 25, 367, "‹     Page 2 of 2     ›", 14, MUTED)
    pdf_preview(b, x + 30, 410, 258, 275)
    b.wrap(x + 30, 706, "The cobalt specimen is stored in cabinet seven.", 252, 15, MUTED)
    b.arrow((455, 524), (541, 524))
    b.arrow((899, 524), (985, 524))
    b.caption("These frames show three scroll positions in the same page.", 820)
    b.save("wireframe-mobile")


def voice_lab_wireframe():
    b = Board("Desktop states", "Voice controls and Developer Lab",
              "The composer accepts a reviewed voice transcript. Developer Lab occupies the evidence panel.", 794)
    b.box((48, 233, 1392, 716), WHITE, LINE, 16)
    b.draw.line((849, 234, 849, 715), fill=LINE, width=2)
    b.text(72, 258, "Research workspace", 20, bold=True)
    b.text(873, 258, "Developer Lab", 20, bold=True)
    b.draw.line((49, 299, 1390, 299), fill=LINE, width=2)
    b.text(73, 334, "Where is cobalt?", 32, bold=True)
    b.text(73, 385, "Cobalt is stored in cabinet seven. [1]", 20)
    b.box((73, 435, 224, 477), MINT, LINE, 8)
    b.text(88, 447, "Read aloud", 17, GREEN, bold=True)
    b.text(240, 448, "Sends the answer text to Smallest AI.", 16, MUTED)
    b.box((73, 537, 822, 682), SOFT, LINE, 12)
    b.text(92, 557, "Where is cobalt?", 21)
    b.text(92, 598, "Microphone recordings are sent to Smallest AI.", 16, MUTED)
    b.text(92, 640, "2 selected  ·  Ollama", 15, MUTED)
    b.box((627, 628, 695, 663), WHITE, LINE, 6)
    b.text(644, 638, "Mic", 15, GREEN, bold=True)
    b.box((704, 628, 795, 663), GREEN, None, 6)
    b.text(731, 638, "Ask", 15, WHITE, bold=True)
    rows = (
        ("Retrieval mode", "Hybrid"), ("Chat model", "qwen2.5:7b"),
        ("Regions considered", "3"), ("Keyword candidates", "1"),
        ("Dense candidates", "3"), ("Total time", "From query trace"),
    )
    for i, (label, value) in enumerate(rows):
        y = 334 + 54 * i
        b.text(874, y, label, 18, MUTED)
        b.text(1154, y, value, 18, bold=True)
        b.draw.line((874, y + 34, 1366, y + 34), fill=LINE, width=1)
    b.caption("Candidate counts come from the two-PDF demo. Voice controls appear when the backend has a key.", 748)
    b.save("wireframe-voice-and-lab")


def proposed_wireframe():
    b = Board("Roadmap wireframe", "Review handwritten notes against a source",
              "Proposed design for OCR review and claim verification.", 750)
    b.box((48, 231, 1392, 670), WHITE, LINE, 17)
    b.text(72, 255, "Compare evidence", 24, bold=True)
    b.box((1164, 249, 1367, 286), GOLD, None, 7)
    b.text(1183, 259, "PROPOSED SCREEN", 16, INK, bold=True, mono=True)
    b.draw.line((49, 307, 1391, 307), fill=LINE, width=2)
    for x, header, document, body in (
        (72, "Handwritten notes", "notes.pdf  ·  Page 4", "TCP is connectionless."),
        (533, "Reference passage", "networking.pdf  ·  Page 12", "TCP is a connection-oriented protocol."),
    ):
        b.text(x, 333, header, 21, bold=True)
        b.text(x, 374, document, 17, MUTED)
        b.box((x, 415, x + 428, 499), MINT, None, 10)
        b.wrap(x + 17, 434, body, 390, 19, INK)
    b.box((72, 524, 246, 568), WHITE, LINE, 7)
    b.text(85, 538, "Correct transcript", 16, GREEN, bold=True)
    b.box((1001, 326, 1368, 644), SOFT, LINE, 12)
    b.text(1020, 350, "Finding", 20, bold=True)
    b.text(1020, 391, "Needs OCR review", 21, GREEN, bold=True)
    b.wrap(1020, 431, "Confirm the handwritten wording before judging whether the sources disagree.",
           330, 18)
    b.box((1020, 535, 1219, 581), GREEN, None, 8)
    b.text(1035, 549, "Recheck evidence", 17, WHITE, bold=True)
    b.caption("A confirmed finding could become a source-linked viva question in a later study workflow.", 701)
    b.save("wireframe-note-review")


if __name__ == "__main__":
    overview()
    system_architecture()
    ingestion()
    query_flow()
    evidence_lifecycle()
    voice_flow()
    data_model()
    desktop_wireframe()
    mobile_wireframe()
    voice_lab_wireframe()
    proposed_wireframe()
