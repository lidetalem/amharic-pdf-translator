import time
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.config import get_settings
from app.services.chunking import chunk_text
from app.services.db import query
from app.services.glossary import merge_glossary
from app.services.pdf_service import PDFInspectionError, inspect_pdf
from app.services.translator import TranslationError, translate_text

router = APIRouter(prefix="/api", tags=["translator"])
ALLOWED_CONTENT_TYPES = {"application/pdf", "application/octet-stream"}


@router.post("/documents/inspect")
async def inspect_document(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Please upload a PDF file.")

    settings = get_settings()
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="PDF exceeds the upload size limit.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="The uploaded file is not a valid PDF.")

    safe_name = f"{uuid4().hex}.pdf"
    destination = settings.upload_dir / safe_name
    destination.write_bytes(data)

    try:
        result = inspect_pdf(destination)
    except PDFInspectionError as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    destination.unlink(missing_ok=True)
    document_id = safe_name.removesuffix(".pdf")
    expired = time.time() - 86400  # uploads and results are kept for one day
    query("delete from docs where created < ?", (expired,))
    query("delete from jobs where created < ?", (expired,))
    query("insert into docs values (?,?,?,?)", (document_id, file.filename, data, time.time()))
    result.pop("pages")

    return {
        "document_id": document_id,
        "filename": Path(file.filename or "document.pdf").name,
        **result,
    }


@router.post("/translate/text")
async def translate_sample(payload: dict):
    source_text = payload.get("text")
    if not isinstance(source_text, str) or not source_text.strip():
        raise HTTPException(status_code=400, detail="'text' must be a non-empty string.")
    if len(source_text) > 12000:
        raise HTTPException(status_code=413, detail="Text sample exceeds the 12,000-character limit.")

    custom_glossary = payload.get("glossary", {})
    if not isinstance(custom_glossary, dict):
        raise HTTPException(status_code=400, detail="'glossary' must be an object.")

    try:
        glossary = merge_glossary(custom_glossary)
        chunks = chunk_text(source_text)
        translated_chunks = [await translate_text(chunk, glossary) for chunk in chunks]
    except (TranslationError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "source_language": "English",
        "target_language": "Amharic",
        "chunk_count": len(chunks),
        "translation": "\n\n".join(translated_chunks),
    }
