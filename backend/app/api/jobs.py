"""Translation jobs stored in the database; finished pages are cached there too."""
import json
import logging
import tempfile
import threading
import time
from pathlib import Path
from uuid import uuid4

import pymupdf
from fastapi import APIRouter, BackgroundTasks, HTTPException, Response

from app.services.db import query
from app.services.engine import cached, load_glossary
from app.services.pdf_translate import translate_pdf
from app.services.translator import translate_blocks

router = APIRouter(prefix="/api", tags=["jobs"])
MAX_PAGES = 500
lock = threading.Lock()  # one translation at a time keeps memory use low


def _run(job_id, data, first, last):
    try:
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "in.pdf"), Path(folder, "out.pdf")
            source.write_bytes(data)
            report = translate_pdf(
                source, target, first, last, cached(translate_blocks, load_glossary()),
                lambda done: query("update jobs set done=? where id=?", (done, job_id)),
                keep_failed=True)
            query("update jobs set status='complete', result=?, failed=? where id=?",
                  (target.read_bytes(), json.dumps(list(report["failed"])), job_id))
    except Exception as exc:
        logging.exception("Job %s failed", job_id)
        query("update jobs set status='failed', error=? where id=?", (str(exc)[:500], job_id))
    finally:
        lock.release()


@router.post("/documents/{document_id}/translate", status_code=202)
def start(document_id: str, tasks: BackgroundTasks, first: int = 1, last: int = 5):
    rows = query("select data from docs where id=?", (document_id,))
    if not rows:
        raise HTTPException(404, "Document not found. Upload it again.")
    data = bytes(rows[0][0])
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        count = len(doc)
    if not (1 <= first <= last <= count) or last - first >= MAX_PAGES:
        raise HTTPException(400, f"Choose 1 to {MAX_PAGES} pages within 1-{count}.")
    if not lock.acquire(blocking=False):
        raise HTTPException(429, "Another translation is running. Try again shortly.")
    job_id = uuid4().hex
    try:
        query("insert into jobs (id,status,done,total,created) values (?,'running',0,?,?)",
              (job_id, last - first + 1, time.time()))
    except Exception:
        lock.release()
        raise
    tasks.add_task(_run, job_id, data, first, last)
    return status(job_id)


@router.get("/jobs/{job_id}")
def status(job_id: str):
    rows = query("select status,done,total,error,failed from jobs where id=?", (job_id,))
    if not rows:
        raise HTTPException(404, "Job not found.")
    state, done, total, error, failed = rows[0]
    if state == "running" and not lock.locked():
        state, error = "failed", "The server restarted. Press Translate again; finished pages are saved."
    return {"job_id": job_id, "status": state, "done": done, "total": total,
            "error": error, "failed_pages": json.loads(failed or "[]")}


@router.get("/jobs/{job_id}/download")
def download(job_id: str):
    rows = query("select result from jobs where id=? and status='complete'", (job_id,))
    if not rows:
        raise HTTPException(409, "Translation is not ready.")
    return Response(bytes(rows[0][0]), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="translated-amharic.pdf"'})
