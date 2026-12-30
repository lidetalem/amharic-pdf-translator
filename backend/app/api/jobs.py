"""In-memory translation jobs. State is lost on restart; use a database and worker for long runs."""
import logging
import re
from uuid import uuid4

import pymupdf
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.services.glossary import merge_glossary
from app.services.pdf_translate import translate_pdf
from app.services.translator import translate_blocks

router = APIRouter(prefix="/api", tags=["jobs"])
MAX_PAGES = 20
jobs: dict[str, dict] = {}


def _run(job_id, source, first, last):
    job = jobs[job_id]
    glossary = merge_glossary()
    try:
        translate_pdf(source, get_settings().output_dir / f"{job_id}.pdf", first, last,
                      lambda texts: translate_blocks(texts, glossary),
                      lambda done: job.update(done=done))
        job["status"] = "complete"
    except Exception as exc:
        logging.exception("Job %s failed", job_id)
        job.update(status="failed", error=str(exc))


@router.post("/documents/{document_id}/translate", status_code=202)
def start(document_id: str, tasks: BackgroundTasks, first: int = 1, last: int = 5):
    source = get_settings().upload_dir / f"{document_id}.pdf"
    if not re.fullmatch(r"[0-9a-f]{32}", document_id) or not source.exists():
        raise HTTPException(404, "Document not found. Upload it again.")
    with pymupdf.open(source) as doc:
        count = len(doc)
    if not (1 <= first <= last <= count) or last - first >= MAX_PAGES:
        raise HTTPException(400, f"Choose 1 to {MAX_PAGES} pages within 1-{count}.")
    if any(j["status"] == "running" for j in jobs.values()):
        raise HTTPException(429, "Another translation is running. Try again shortly.")
    job_id = uuid4().hex
    jobs[job_id] = {"job_id": job_id, "status": "running", "done": 0, "total": last - first + 1}
    tasks.add_task(_run, job_id, source, first, last)
    return jobs[job_id]


@router.get("/jobs/{job_id}")
def status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found. The server may have restarted.")
    return jobs[job_id]


@router.get("/jobs/{job_id}/download")
def download(job_id: str):
    if jobs.get(job_id, {}).get("status") != "complete":
        raise HTTPException(409, "Translation is not ready.")
    return FileResponse(get_settings().output_dir / f"{job_id}.pdf",
                        media_type="application/pdf", filename="translated-amharic.pdf")
