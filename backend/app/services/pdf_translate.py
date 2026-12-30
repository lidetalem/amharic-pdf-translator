"""Replace English text blocks with Amharic, leaving images and line art in place."""
from html import escape
from pathlib import Path
from typing import Callable

import pymupdf


def _blocks(page):
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        spans = [s for line in block["lines"] for s in line["spans"]]
        text = " ".join("".join(s["text"] for s in line["spans"]).strip() for line in block["lines"]).strip()
        if any(c.isascii() and c.isalpha() for c in text):
            main = max(spans, key=lambda s: len(s["text"]))
            yield pymupdf.Rect(block["bbox"]), text, main["size"], main["color"]


def translate_pdf(source: Path, target: Path, first: int, last: int,
                  translate: Callable[[list[str]], list[str]],
                  progress: Callable[[int], None] = lambda done: None) -> None:
    with pymupdf.open(source) as doc:
        doc.select(list(range(first - 1, last)))
        for number, page in enumerate(doc):
            blocks = list(_blocks(page))
            if blocks:
                translated = translate([b[1] for b in blocks])  # before erasing anything
                for rect, *_ in blocks:
                    page.add_redact_annot(rect, fill=False)
                page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                                      graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
                for (rect, _, size, color), text in zip(blocks, translated):
                    css = f"* {{font-size:{size:.1f}px;color:#{color:06x};margin:0;line-height:1.15}}"
                    # scale_low=0 shrinks text until it fits the original box
                    page.insert_htmlbox(rect, f"<div>{escape(text)}</div>", css=css, scale_low=0)
            progress(number + 1)
        doc.subset_fonts()
        doc.save(target, garbage=3, deflate=True)
