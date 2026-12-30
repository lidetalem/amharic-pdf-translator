"""Starter healthcare glossary. Have a qualified Amharic healthcare reviewer approve terms."""
DEFAULT_GLOSSARY: dict[str, str] = {
    "HIV": "ኤችአይቪ (HIV)",
    "AIDS": "ኤድስ (AIDS)",
    "HIV Testing Services": "የኤችአይቪ ምርመራ አገልግሎቶች",
    "Counseling": "ምክር አገልግሎት",
    "Prevention": "መከላከል",
    "Treatment": "ሕክምና",
    "Index Case Testing": "የመነሻ ታካሚ ምርመራ",
    "Provider-Initiated Testing and Counseling": "በጤና አገልግሎት ሰጪ የሚጀመር ምርመራና ምክር",
    "HIV Self-Testing": "የኤችአይቪ ራስን መመርመር",
    "Antiretroviral Therapy": "የፀረ-ኤችአይቪ መድኃኒት ሕክምና",
}


def merge_glossary(custom: dict[str, str] | None = None) -> dict[str, str]:
    merged = DEFAULT_GLOSSARY.copy()
    if custom:
        for source, target in custom.items():
            if not isinstance(source, str) or not isinstance(target, str):
                raise ValueError("Glossary keys and values must be strings.")
            if not source.strip() or not target.strip():
                raise ValueError("Glossary terms cannot be blank.")
            merged[source.strip()] = target.strip()
    return merged
