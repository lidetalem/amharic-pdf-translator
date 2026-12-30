import pymupdf

from app.services import db, engine
from app.services.pdf_translate import translate_pdf


def test_cache_prevents_repeat_requests(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "CACHE_FILE", tmp_path / "c.db")
    calls = []
    run = engine.cached(lambda t, g: calls.append(t) or ["ሰላም"], {})
    assert run(["Hello"]) == run(["Hello"]) == ["ሰላም"]
    assert len(calls) == 1


def test_table_cells_stay_separate_and_failures_are_reported(tmp_path):
    source, target = tmp_path / "in.pdf", tmp_path / "out.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    for x in (50, 200, 350):
        page.draw_line((x, 50), (x, 110))
    for y in (50, 80, 110):
        page.draw_line((50, y), (350, y))
    for point, word in (((55, 70), "Test"), ((205, 70), "Result"), ((55, 100), "Date"), ((205, 100), "Name")):
        page.insert_text(point, word)
    doc.new_page().insert_text((72, 72), "Fail here")
    doc.save(source)
    seen = []

    def fake(texts):
        if "Fail here" in texts:
            raise RuntimeError("boom")
        seen.extend(texts)
        return ["ሰላም"] * len(texts)

    report = translate_pdf(source, target, 1, 2, fake, keep_failed=True)
    assert sorted(seen) == ["Date", "Name", "Result", "Test"]
    assert list(report["failed"]) == [2]
    with pymupdf.open(target) as out:
        assert len(out) == 2 and "Fail here" in out[1].get_text()
