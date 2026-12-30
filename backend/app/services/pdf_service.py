from pathlib import Path
import fitz


class PDFInspectionError(ValueError):
    pass


def inspect_pdf(path: Path) -> dict:
    """Return safe structural information without changing the source PDF."""
    try:
        with fitz.open(path) as document:
            if document.is_encrypted:
                raise PDFInspectionError("Encrypted PDFs are not supported yet.")
            pages = []
            for index, page in enumerate(document):
                blocks = page.get_text("blocks")
                text_blocks = [
                    {
                        "block_number": block_no,
                        "bbox": [round(float(v), 2) for v in block[:4]],
                        "text": block[4].strip(),
                    }
                    for block_no, block in enumerate(blocks)
                    if len(block) > 4 and isinstance(block[4], str) and block[4].strip()
                ]
                pages.append({
                    "page_number": index + 1,
                    "width": round(page.rect.width, 2),
                    "height": round(page.rect.height, 2),
                    "text_block_count": len(text_blocks),
                    "text_blocks": text_blocks,
                    "image_count": len(page.get_images(full=True)),
                    "has_extractable_text": bool(text_blocks),
                })
            return {
                "page_count": len(document),
                "metadata": document.metadata,
                "pages": pages,
            }
    except (fitz.FileDataError, RuntimeError) as exc:
        raise PDFInspectionError(f"Could not read PDF: {exc}") from exc
