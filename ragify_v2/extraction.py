import re
from dataclasses import dataclass

import pymupdf


@dataclass(frozen=True)
class Region:
    page: int
    bbox: tuple[float, float, float, float]
    text: str
    kind: str = "text"


def normalize(page: pymupdf.Page, bounds) -> tuple[float, float, float, float]:
    box = pymupdf.Rect(bounds) * page.rotation_matrix
    box &= page.rect
    return tuple(
        round(value, 6)
        for value in (
            box.x0 / page.rect.width,
            box.y0 / page.rect.height,
            box.x1 / page.rect.width,
            box.y1 / page.rect.height,
        )
    )


def extract(pdf: bytes) -> tuple[int, list[Region]]:
    evidence = []
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        if document.needs_pass or not 1 <= len(document) <= 350:
            raise ValueError("Upload an unlocked PDF with 1 to 350 pages.")
        for page in document:
            layout = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT, sort=True)
            for block in layout["blocks"]:
                lines = block.get("lines", [])
                # Keep groups short and preserve real coordinates for wrapped text.
                for offset in range(0, len(lines), 5):
                    group = lines[offset : offset + 5]
                    text = "\n".join(
                        "".join(span["text"] for span in line["spans"]).strip() for line in group
                    ).strip()
                    if text:
                        bounds = pymupdf.Rect(group[0]["bbox"])
                        for line in group[1:]:
                            bounds |= pymupdf.Rect(line["bbox"])
                        evidence.append(Region(page.number + 1, normalize(page, bounds), text))
            for table in page.find_tables().tables:
                rows = table.extract()
                headers = table.header.names
                for index, row in enumerate(rows):
                    values = [
                        f"{name}: {value}" if name else value
                        for name, value in zip(headers, row)
                        if value and value != name
                    ]
                    if values:
                        evidence.append(Region(
                            page.number + 1, normalize(page, table.rows[index].bbox),
                            " | ".join(values), "table"
                        ))
            captions = [
                (pymupdf.Rect(block["bbox"]), text)
                for block in layout["blocks"]
                if (text := " ".join(
                    "".join(span["text"] for span in line["spans"]).strip()
                    for line in block.get("lines", [])
                )) and re.match(r"^(figure|fig\.)\s+\d+", text, flags=re.IGNORECASE)
            ]
            for image in page.get_image_info():
                box = pymupdf.Rect(image["bbox"])
                nearby = [
                    (bounds.y0 - box.y1, caption) for bounds, caption in captions
                    if 0 <= bounds.y0 - box.y1 <= 64 and min(box.x1, bounds.x1) > max(box.x0, bounds.x0)
                ]
                if nearby:
                    _, caption = min(nearby)
                    evidence.append(Region(page.number + 1, normalize(page, box), caption, "figure"))
        return len(document), evidence


def render_page(pdf: bytes, number: int) -> bytes:
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        page = document[number - 1]
        scale = min(1400 / page.rect.width, 1800 / page.rect.height)
        return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")
