"""Replace English text blocks with Amharic, leaving images and line art in place."""
from html import escape
from pathlib import Path
from typing import Callable

import pymupdf


def _english(text):
    return any(c.isascii() and c.isalpha() for c in text)


def _blocks(page, textpage=None):
    """Text units with position and style. Table cells are kept separate."""
    cells = [pymupdf.Rect(c) for t in page.find_tables().tables for c in t.cells if c]
    data = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT, textpage=textpage)
    for block in data["blocks"]:
        groups = {}
        for line in block["lines"]:
            box = pymupdf.Rect(line["bbox"])
            middle = (box.tl + box.br) / 2
            key = next((i for i, c in enumerate(cells) if middle in c), -1)
            groups.setdefault(key, []).append(line)
        for lines in groups.values():
            spans = [s for line in lines for s in line["spans"]]
            text = " ".join("".join(s["text"] for s in l["spans"]).strip() for l in lines).strip()
            if _english(text):
                rect = pymupdf.Rect(lines[0]["bbox"])
                for line in lines[1:]:
                    rect |= pymupdf.Rect(line["bbox"])
                main = max(spans, key=lambda s: len(s["text"]))
                yield rect, text, main["size"], main["color"], bool(main["flags"] & 16)


def translate_pdf(source: Path, target: Path, first: int, last: int,
                  translate: Callable[[list[str]], list[str]],
                  progress: Callable[[int], None] = lambda done: None,
                  *, font: Path | None = None, ocr: bool = False,
                  replace_image_text: bool = False, keep_failed: bool = False,
                  checkpoint: Callable[[], None] = lambda: None) -> dict:
    """Translate pages first..last into target and return a validation report."""
    report = {"failed": {}, "small_text": [], "has_images": [], "no_text": [], "ocr": {}}
    archive = pymupdf.Archive(str(font.parent)) if font else None
    face = f'@font-face {{font-family:am;src:url("{font.name}")}} *{{font-family:am}}' if font else ""
    failures_in_row = 0
    with pymupdf.open(source) as doc:
        doc.select(list(range(first - 1, last)))
        for index, page in enumerate(doc):
            checkpoint()  # blocks while paused, raises when stopped
            number = first + index
            try:
                blocks = list(_blocks(page))
                images = bool(page.get_images())
                if images:
                    report["has_images"].append(number)
                scanned = False
                if not page.get_text().strip():
                    if ocr and images:
                        blocks = list(_blocks(page, page.get_textpage_ocr(language="eng", dpi=200, full=True)))
                        scanned = True
                    if not blocks:
                        report["no_text"].append(number)
                if blocks:
                    translated = translate([b[1] for b in blocks])  # before erasing anything
                    if scanned and not replace_image_text:
                        report["ocr"][number] = translated
                    else:
                        if not scanned:
                            for rect, *_ in blocks:
                                page.add_redact_annot(rect, fill=False)
                            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                                                  graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
                        for (rect, _, size, color, bold), text in zip(blocks, translated):
                            if scanned:
                                page.draw_rect(rect, color=None, fill=(1, 1, 1))
                            css = (f"{face} *{{font-size:{size:.1f}px;color:#{color:06x};margin:0;"
                                   f"line-height:1.15;font-weight:{'bold' if bold else 'normal'}}}")
                            _, scale = page.insert_htmlbox(rect, f"<div>{escape(text)}</div>",
                                                           css=css, scale_low=0, archive=archive)
                            if scale < 0.6 and number not in report["small_text"]:
                                report["small_text"].append(number)
                failures_in_row = 0
            except Exception as exc:
                failures_in_row += 1
                if not keep_failed or failures_in_row >= 3:
                    raise
                report["failed"][number] = str(exc)  # page stays in English
            progress(index + 1)
        doc.subset_fonts()
        doc.save(target, garbage=3, deflate=True)
    return report
