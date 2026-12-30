"""Resumable document translation: every translated page is cached on disk."""
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from app.core.config import get_settings
from app.services.glossary import DEFAULT_GLOSSARY, merge_glossary
from app.services.pdf_translate import translate_pdf
from app.services.translator import translate_blocks, usage

GLOSSARY_FILE = Path("glossary.json")
CACHE_FILE = Path("cache/translations.db")


def load_glossary() -> dict[str, str]:
    if not GLOSSARY_FILE.exists():
        GLOSSARY_FILE.write_text(json.dumps(DEFAULT_GLOSSARY, ensure_ascii=False, indent=2), "utf-8")
    return merge_glossary(json.loads(GLOSSARY_FILE.read_text("utf-8-sig")))


def cached(translate, glossary):
    """Wrap a translator so finished requests are never paid for twice."""
    CACHE_FILE.parent.mkdir(exist_ok=True)

    def run(texts):
        raw = json.dumps([get_settings().gemini_model, glossary, texts], ensure_ascii=False, sort_keys=True)
        key = hashlib.sha256(raw.encode()).hexdigest()
        with closing(sqlite3.connect(CACHE_FILE)) as db, db:
            db.execute("create table if not exists t (k text primary key, v text)")
            row = db.execute("select v from t where k=?", (key,)).fetchone()
        if row:
            return json.loads(row[0])
        result = translate(texts, glossary)
        with closing(sqlite3.connect(CACHE_FILE)) as db, db:
            db.execute("insert or replace into t values (?,?)", (key, json.dumps(result, ensure_ascii=False)))
        return result
    return run


def translate_document(source: Path, out_dir: Path, first: int, last: int, **options) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{source.stem}_amharic_p{first}-{last}.pdf"
    if target.resolve() == source.resolve():
        raise ValueError("Output would overwrite the original PDF.")
    glossary = load_glossary()
    before = dict(usage)
    report = translate_pdf(source, target, first, last, cached(translate_blocks, glossary),
                           keep_failed=True, **options)
    spent = {k: usage[k] - before[k] for k in usage}
    price_in, price_out = os.getenv("PRICE_INPUT_PER_M"), os.getenv("PRICE_OUTPUT_PER_M")
    if price_in and price_out:
        spent["estimated_usd"] = round((spent["input_tokens"] * float(price_in)
                                        + spent["output_tokens"] * float(price_out)) / 1e6, 4)
    report["usage_this_run"] = spent
    ocr = report.pop("ocr")
    if ocr:
        text = "\n\n".join(f"--- page {n} ---\n" + "\n".join(t) for n, t in ocr.items())
        target.with_suffix(".ocr.txt").write_text(text, "utf-8")
        report["ocr_text_only_pages"] = list(ocr)
    target.with_suffix(".report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    return target
