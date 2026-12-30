from app.services.glossary import DEFAULT_GLOSSARY, merge_glossary


def test_default_glossary_contains_hiv():
    assert "HIV" in DEFAULT_GLOSSARY


def test_custom_glossary_overrides_default():
    glossary = merge_glossary({"HIV": "approved term"})
    assert glossary["HIV"] == "approved term"
