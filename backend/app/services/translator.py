import asyncio
import json
import logging
import time
from functools import lru_cache

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)
usage = {"input_tokens": 0, "output_tokens": 0}

SYSTEM_INSTRUCTION = """You are a professional English-to-Amharic translator.
Translate the supplied text into clear, natural, formal Amharic suitable for a
healthcare training manual. Preserve meaning exactly. Do not add clinical advice.
Preserve numbers, dates, percentages, citations, names, acronyms and placeholders.
Keep the original paragraph structure. If a term is an acronym such as HIV or AIDS,
retain the acronym. Return only the translation, without commentary."""


class TranslationError(RuntimeError):
    """Raised when the translation provider cannot return a translation."""


@lru_cache(maxsize=1)
def _client() -> genai.Client:
    key = get_settings().gemini_api_key
    if not key:
        raise TranslationError("GEMINI_API_KEY is not configured on the server.")
    return genai.Client(api_key=key)


async def translate_text(text: str, glossary: dict[str, str] | None = None) -> str:
    if not text.strip():
        return text

    glossary_lines = ""
    if glossary:
        glossary_lines = "\nUse these approved term translations consistently:\n" + "\n".join(
            f"- {source}: {target}" for source, target in glossary.items()
        )

    prompt = f"{SYSTEM_INSTRUCTION}{glossary_lines}\n\nTEXT TO TRANSLATE:\n{text}"
    settings = get_settings()
    last_error: Exception | None = None

    for attempt in range(settings.gemini_max_retries):
        try:
            response = await asyncio.to_thread(
                _client().models.generate_content,
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=32768,
                ),
            )
            result = (response.text or "").strip()
            if not result:
                raise TranslationError("Gemini returned an empty translation.")
            return result
        except Exception as exc:  # provider exceptions vary by SDK version
            last_error = exc
            logger.warning("Gemini request failed (attempt %s): %s", attempt + 1, exc)
            if attempt + 1 < settings.gemini_max_retries:
                await asyncio.sleep(min(2 ** attempt, 8))

    raise TranslationError(f"Translation failed after retries: {last_error}") from last_error


def translate_blocks(texts: list[str], glossary: dict[str, str]) -> list[str]:
    """Translate one page's blocks in a single request, keeping order and count."""
    client = _client()  # a missing key fails at once, without retries
    settings = get_settings()
    terms = "\n".join(f"- {k}: {v}" for k, v in glossary.items())
    prompt = ("Translate each string in this JSON array. Return a JSON array of strings "
              f"with the same length and order.\nApproved terms:\n{terms}\n\n"
              + json.dumps(texts, ensure_ascii=False))
    for attempt in range(settings.gemini_max_retries):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model, contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    max_output_tokens=32768))
            meta = response.usage_metadata
            if meta:
                usage["input_tokens"] += meta.prompt_token_count or 0
                usage["output_tokens"] += (meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0)
            result = json.loads(response.text or "")
            if (not isinstance(result, list) or len(result) != len(texts)
                    or not all(isinstance(r, str) and r.strip() for r in result)):
                raise TranslationError("Gemini returned a mismatched block list.")
            return result
        except Exception as exc:
            logger.warning("Block translation failed (attempt %s): %s", attempt + 1, exc)
            if attempt + 1 == settings.gemini_max_retries:
                raise TranslationError(f"Translation failed after retries: {exc}") from exc
            time.sleep(30 * (attempt + 1) if "429" in str(exc) else 2 ** (attempt + 1))
