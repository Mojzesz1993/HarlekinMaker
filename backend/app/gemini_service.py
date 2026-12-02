"""Serwis integracji z Google Gemini API (google-genai) z obsługą retry, fallbacku modeli przy 404/503, safety i telemetrii tokenów."""

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from .database import add_project_tokens, get_conn, get_raw_api_key

logger = logging.getLogger("harlekin.gemini")

T = TypeVar("T", bound=BaseModel)

CURATED_DEFAULT_MODELS = [
    {
        "id": "gemini-3.5-flash-lite",
        "display_name": "Gemini 3.5 Flash Lite (Rekomendowany — najszybszy i najstabilniejszy bez błędów 503)",
    },
    {
        "id": "gemini-3.8-flash",
        "display_name": "Gemini 3.8 Flash (Najnowszy model główny — w godzinach szczytu przełącza się awaryjnie na 3.5 Lite)",
    },
    {
        "id": "gemini-3.7-flash",
        "display_name": "Gemini 3.7 Flash",
    },
    {
        "id": "gemini-3.5-flash",
        "display_name": "Gemini 3.5 Flash",
    },
    {
        "id": "gemini-3.1-flash-lite",
        "display_name": "Gemini 3.1 Flash Lite",
    },
]

FALLBACK_MODEL_CHAIN = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
]

# Krótkotrwała pamięć przeciążonych modeli (model_id -> timestamp wygaśnięcia blokady 503)
_overloaded_until: Dict[str, float] = {}


def _normalize_model_id(model: str) -> str:
    m = (model or "").strip().replace("models/", "")
    if m.startswith("gemini-2.5"):
        return "gemini-3.5-flash-lite"
    return m or "gemini-3.5-flash-lite"


def _build_candidate_models(primary_model: str) -> List[str]:
    now = time.time()
    primary = _normalize_model_id(primary_model)
    raw_chain = [primary] + [fb for fb in FALLBACK_MODEL_CHAIN if fb != primary]
    # Modele nieoznaczone jako chwilowo przeciążone idą na początek, przeciążone na koniec
    healthy = [m for m in raw_chain if _overloaded_until.get(m, 0) <= now]
    cooling = [m for m in raw_chain if _overloaded_until.get(m, 0) > now]
    return healthy + cooling


def _is_permanent_model_error(err_text: str) -> bool:
    low = err_text.lower()
    return (
        "404" in low
        or "not_found" in low
        or "no longer available" in low
        or "limit: 0" in low
    )


def _is_overload_or_rate_error(err_text: str) -> bool:
    low = err_text.lower()
    return (
        "503" in low
        or "unavailable" in low
        or "high demand" in low
        or ("429" in low and "limit: 0" not in low)
    )


def _build_client(override_api_key: Optional[str] = None) -> genai.Client:
    api_key = (override_api_key or get_raw_api_key()).strip()
    if not api_key:
        raise ValueError(
            "Brak klucza Gemini API. Wprowadź klucz w Ustawieniach API (prawy górny róg) lub ustaw zmienną GEMINI_API_KEY w pliku .env."
        )
    return genai.Client(api_key=api_key)


def _literary_safety_settings() -> List[types.SafetySetting]:
    """Konfiguracja filtrów odpowiednia dla fikcji literackiej (romans, kryminał, thriller)."""
    categories = [
        types.HarmCategory.HARM_CATEGORY_HARASSMENT,
        types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
        types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
        types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
    ]
    return [
        types.SafetySetting(
            category=cat,
            threshold=types.HarmBlockThreshold.BLOCK_ONLY_HIGH,
        )
        for cat in categories
    ]


def _record_usage(project_id: Optional[str], response: Any) -> None:
    if not project_id or not response:
        return
    usage = getattr(response, "usage_metadata", None)
    if not usage:
        return
    prompt_t = getattr(usage, "prompt_token_count", 0) or 0
    cand_t = getattr(usage, "candidates_token_count", 0) or 0
    thoughts_t = getattr(usage, "thoughts_token_count", 0) or 0
    add_project_tokens(project_id, int(prompt_t), int(cand_t) + int(thoughts_t))


def list_available_models(override_api_key: Optional[str] = None) -> List[Dict[str, str]]:
    """Pobiera listę modeli tekstowych obsługujących generateContent z konta Gemini API."""
    seen = set()
    live_models: List[Dict[str, str]] = []

    try:
        client = _build_client(override_api_key)
        for m in client.models.list():
            raw_name = getattr(m, "name", "") or ""
            model_id = raw_name.replace("models/", "")
            if not model_id.startswith("gemini"):
                continue
            low = model_id.lower()
            if any(
                skip in low
                for skip in [
                    "gemini-2.5",
                    "embedding",
                    "imagen",
                    "image",
                    "banana",
                    "veo",
                    "tts",
                    "audio",
                    "aqa",
                    "vision",
                    "robotics",
                ]
            ):
                continue
            actions = getattr(m, "supported_actions", None) or []
            if actions and "generateContent" not in actions:
                continue
            if model_id not in seen:
                seen.add(model_id)
                disp = getattr(m, "display_name", "") or model_id
                live_models.append({"id": model_id, "display_name": f"{disp} ({model_id})"})
    except Exception as exc:
        logger.warning("Nie udało się pobrać dynamicznej listy modeli: %s", exc)

    if not live_models:
        return list(CURATED_DEFAULT_MODELS)

    live_by_id = {m["id"]: m for m in live_models}
    ordered: List[Dict[str, str]] = []
    used = set()
    for curated in CURATED_DEFAULT_MODELS:
        if curated["id"] in live_by_id:
            ordered.append(curated)
            used.add(curated["id"])
    for item in live_models:
        if item["id"] not in used:
            ordered.append(item)
            used.add(item["id"])
    return ordered


async def generate_structured(
    project_id: Optional[str],
    model: str,
    system_instruction: str,
    prompt: str,
    response_schema: Type[T],
    temperature: float = 0.75,
) -> T:
    """Wywołuje Gemini API ze schematem Pydantic oraz wielofalowym fallbackiem przy błędach 503/404."""
    client = _build_client()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        response_mime_type="application/json",
        response_schema=response_schema,
        safety_settings=_literary_safety_settings(),
    )

    last_err: Optional[Exception] = None
    # Do 3 fal po dostępnych modelach z rosnącym odstępem przy chwilowym przeciążeniu 503
    for wave in range(1, 4):
        candidates = _build_candidate_models(model)
        for cand_model in candidates:
            try:
                response = await asyncio.to_thread(
                    client.models.generate_content,
                    model=cand_model,
                    contents=prompt,
                    config=config,
                )
                _overloaded_until.pop(cand_model, None)
                _record_usage(project_id, response)
                parsed = getattr(response, "parsed", None)
                if parsed is not None and isinstance(parsed, response_schema):
                    return parsed
                raw_text = (response.text or "").strip()
                if not raw_text:
                    raise RuntimeError("Model zwrócił pustą odpowiedź JSON.")
                return response_schema.model_validate_json(raw_text)
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                logger.warning(
                    "Błąd strukturalny Gemini [fala=%d, model=%s]: %s",
                    wave,
                    cand_model,
                    err_str[:220],
                )
                if _is_permanent_model_error(err_str):
                    _overloaded_until[cand_model] = time.time() + 3600
                    continue
                if _is_overload_or_rate_error(err_str):
                    _overloaded_until[cand_model] = time.time() + 180
                    continue
                await asyncio.sleep(2)

        if wave < 3:
            wait_s = 4 * wave
            if project_id:
                with get_conn() as conn:
                    conn.execute(
                        "UPDATE projects SET job_message = ? WHERE id = ?",
                        (
                            f"Serwery Gemini są chwilowo obciążone (503) — automatyczne ponawianie próby (fala {wave + 1}/3 za {wait_s}s)...",
                            project_id,
                        ),
                    )
            await asyncio.sleep(wait_s)

    raise RuntimeError(f"Błąd komunikacji z Gemini API ({model}): {last_err}")


async def generate_prose(
    project_id: Optional[str],
    model: str,
    system_instruction: str,
    prompt: str,
    temperature: float = 0.85,
    max_output_tokens: int = 16384,
) -> str:
    """Generuje czysty tekst literacki sceny z wielofalowym fallbackiem przy błędach 503/404."""
    client = _build_client()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        safety_settings=_literary_safety_settings(),
    )

    last_err: Optional[Exception] = None
    for wave in range(1, 4):
        candidates = _build_candidate_models(model)
        for cand_model in candidates:
            try:
                response = await asyncio.to_thread(
                    client.models.generate_content,
                    model=cand_model,
                    contents=prompt,
                    config=config,
                )
                _overloaded_until.pop(cand_model, None)
                _record_usage(project_id, response)
                text = (response.text or "").strip()
                if not text:
                    finish_reason = ""
                    cands = getattr(response, "candidates", None)
                    if cands:
                        finish_reason = str(getattr(cands[0], "finish_reason", ""))
                    raise RuntimeError(
                        f"Model zwrócił pusty tekst (powód zakończenia: {finish_reason or 'nieznany'}). "
                        "Jeśli parametr Pikantność/Mroczność jest bardzo wysoki, spróbuj go nieznacznie obniżyć."
                    )
                return _clean_prose_markdown_artifacts(text)
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                logger.warning(
                    "Błąd generowania prozy Gemini [fala=%d, model=%s]: %s",
                    wave,
                    cand_model,
                    err_str[:220],
                )
                if _is_permanent_model_error(err_str):
                    _overloaded_until[cand_model] = time.time() + 3600
                    continue
                if _is_overload_or_rate_error(err_str):
                    _overloaded_until[cand_model] = time.time() + 180
                    continue
                await asyncio.sleep(2)

        if wave < 3:
            await asyncio.sleep(5 * wave)

    raise RuntimeError(f"Błąd generowania tekstu w Gemini API ({model}): {last_err}")


def _clean_prose_markdown_artifacts(text: str) -> str:
    """Usuwa przypadkowe nagłówki rozdziałów/scen, jeśli model mimo zakazu dodał je na początku."""
    lines = text.splitlines()
    cleaned: List[str] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if idx < 3 and (
            stripped.startswith("# ")
            or stripped.startswith("## ")
            or stripped.startswith("### ")
            or stripped.lower().startswith("scena ")
            or stripped.lower().startswith("scene ")
            or stripped.lower().startswith("rozdział ")
            or stripped.lower().startswith("chapter ")
        ):
            continue
        cleaned.append(line)
    return "\n".join(cleaned).strip()
