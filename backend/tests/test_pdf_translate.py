import pymupdf

from app.services.pdf_translate import translate_pdf


def test_replaces_english_with_amharic(tmp_path):
    source, target = tmp_path / "in.pdf", tmp_path / "out.pdf"
    doc = pymupdf.open()
    for _ in range(2):
        page = doc.new_page()
        page.insert_text((72, 72), "HIV Testing Services", fontsize=18, color=(0, 0, 0.6))
        page.draw_rect(pymupdf.Rect(60, 45, 400, 95))
    doc.save(source)
    translate_pdf(source, target, 2, 2, lambda texts: ["የኤችአይቪ ምርመራ አገልግሎቶች" for _ in texts])
    with pymupdf.open(target) as out:
        text = out[0].get_text()
        assert len(out) == 1 and "Testing" not in text and "ምርመራ" in text
        assert out[0].get_drawings()
