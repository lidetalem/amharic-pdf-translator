from app.services.chunking import chunk_text


def test_chunk_text_preserves_all_content():
    source = "First paragraph.\n\n" + ("Second paragraph " * 200)
    chunks = chunk_text(source, max_chars=500)
    assert len(chunks) > 1
    assert all(len(chunk) <= 500 for chunk in chunks)
    assert "First paragraph." in chunks[0]
    assert "".join(chunks).replace("\n", "").replace(" ", "") == source.replace("\n", "").replace(" ", "")


def test_empty_text_returns_no_chunks():
    assert chunk_text("  \n ") == []
