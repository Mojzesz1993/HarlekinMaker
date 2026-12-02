"""Serwis Kreatora Okładki i Strony Tytułowej: generowanie copywritingu wydawniczego oraz ilustracji AI (Nano Banana + artystyczne SVG)."""

import asyncio
import base64
import json
import logging
import re
from typing import Any, Dict, Optional

from google.genai import types

from .database import get_conn, get_cover_png_path, get_project_full, get_settings, utc_now_iso
from .gemini_service import _build_client, _record_usage, generate_structured
from .schemas import CoverCopyGenerationOutput, CoverDesign, CoverSvgArtOutput

logger = logging.getLogger("harlekin.cover")

RASTER_IMAGE_MODELS = [
    "gemini-3.1-flash-lite-image",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-image",
]


def _sanitize_svg(svg_raw: str) -> str:
    """Czyści wygenerowany kod SVG ze skryptów lub przypadkowych znaczników <text>."""
    svg = svg_raw.strip()
    match = re.search(r"<svg[\s\S]*?</svg>", svg, flags=re.IGNORECASE)
    if match:
        svg = match.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<text[\s\S]*?</text>", "", svg, flags=re.IGNORECASE)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return svg


async def generate_cover_copy(project_id: str) -> CoverCopyGenerationOutput:
    """Generuje komplet materiałów wydawniczych na okładkę i karty tytułowe powieści."""
    project = get_project_full(project_id)
    if not project:
        raise ValueError("Nie znaleziono projektu.")

    settings = get_settings()
    model = settings["planning_model"]
    lang = project["target_language"]
    params = project.get("parameters", {})
    bible = project.get("story_bible", {})

    chars_brief = ", ".join(
        f"{c.get('name')} ({c.get('role')})" for c in (bible.get("characters") or [])[:4]
    )

    sys_inst = (
        f"Jesteś dyrektorem artystycznym i redaktorem wydawniczym bestsellerów w języku: {lang}. "
        "Tworzysz magnetyczne materiały okładkowe (tagline, blurb na IV stronę okładki, dedykację, motto/epigraf oraz koncepcję ilustracji)."
    )

    prompt = f"""Przygotuj komplet tekstów na okładkę oraz stronę tytułową i przedtytułową dla poniższej powieści.
Wszystkie teksty (poza ewentualnym technicznym opisem ilustracji `art_prompt_suggestion`, który może być po polsku) napisz w języku: {lang}.

TYTUŁ: {project['title']}
PODTYTUŁ: {project.get('subtitle', '')}
GATUNEK: {params.get('genre', '')} | KLIMAT: {params.get('climate', '')}
TEMAT / ZARYS: {project['topic']}
LOGLINE: {project.get('logline', '')}
GŁÓWNI BOHATEROWIE: {chars_brief or 'wg zarysu fabuły'}
OŚ KONFLIKTU: {bible.get('main_conflict_and_arc', '')}
"""

    return await generate_structured(
        project_id=project_id,
        model=model,
        system_instruction=sys_inst,
        prompt=prompt,
        response_schema=CoverCopyGenerationOutput,
        temperature=0.8,
    )


async def _try_raster_cover_image(project_id: str, visual_prompt: str) -> Optional[str]:
    """Próbuje wygenerować malarską ilustrację rastrową przez modele Gemini Image (dla kluczy z aktywnym planem płatnym)."""
    client = _build_client()
    full_prompt = (
        f"Atmospheric vertical book cover illustration (aspect ratio 5:8), painterly masterpiece artwork, "
        f"rich lighting and depth, NO TEXT, NO LETTERS, NO TYPOGRAPHY, NO WORDS anywhere in the image. "
        f"Scene and mood: {visual_prompt}"
    )

    for img_model in RASTER_IMAGE_MODELS:
        try:
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=img_model,
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )
            _record_usage(project_id, response)
            cands = getattr(response, "candidates", None) or []
            for cand in cands:
                parts = getattr(cand.content, "parts", None) or []
                for part in parts:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        mime = getattr(inline, "mime_type", "image/png") or "image/png"
                        b64 = base64.b64encode(inline.data).decode("ascii")
                        return f"data:{mime};base64,{b64}"
        except Exception as exc:
            logger.info("Model obrazkowy %s niedostępny na tym kluczu (%s) — przejdę do generatora SVG.", img_model, str(exc)[:120])
            if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                break
    return None


async def generate_cover_artwork(
    project_id: str,
    custom_art_prompt: str = "",
    prefer_raster: bool = True,
) -> Dict[str, Any]:
    """Generuje ilustrację okładki: próbuje modelu rastrowego Gemini Image, a na darmowym kluczu tworzy bogatą wielowarstwową ilustrację artystyczną SVG."""
    project = get_project_full(project_id)
    if not project:
        raise ValueError("Nie znaleziono projektu.")

    params = project.get("parameters", {})
    bible = project.get("story_bible", {})
    visual_desc = custom_art_prompt.strip() or (
        f"Gatunek: {params.get('genre', '')}. Klimat: {params.get('climate', '')}. "
        f"Tytuł: {project['title']}. Motyw: {project.get('logline') or project['topic']}"
    )

    if prefer_raster:
        raster_data_url = await _try_raster_cover_image(project_id, visual_desc)
        if raster_data_url:
            return {
                "mode": "raster_ai",
                "background_image_data_url": raster_data_url,
                "background_svg": "",
            }

    # Wielowarstwowa artystyczna ilustracja wektorowa SVG generowana przez model tekstowy Gemini
    settings = get_settings()
    model = settings["planning_model"]

    sys_inst = (
        "Jesteś wybitnym ilustratorem okładek książkowych specjalizującym się w nastrojowej, wielowarstwowej grafice wektorowej SVG "
        "(w stylu współczesnego plakatu literackiego, Penguin Deluxe i ilustrowanych okładek Romantasy/Thriller/Harlekin)."
    )

    prompt = f"""Stwórz bogatą, wielowarstwową, artystyczną ilustrację tła okładki w formacie SVG (`viewBox="0 0 800 1280"`) dla powieści:
- Tytuł: {project['title']}
- Gatunek: {params.get('genre', '')}
- Klimat: {params.get('climate', '')}
- Wizja sceny / symbolika: {visual_desc}
- Świat / lokacje: {', '.join(l.get('name', '') for l in (bible.get('locations') or [])[:3])}

ZASADY PROJEKTOWANIA SVG (BARDZO WAŻNE):
1. Zwróć poprawny kod `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 1280" width="800" height="1280">...</svg>`.
2. CAŁKOWITY ZAKAZ używania znaczników `<text>` i liter! Tytuł i nazwisko autora zostaną nałożone osobno przez silnik typograficzny.
3. Zbuduj głębię z co najmniej 6–10 warstw w `<defs>` i grupach `<g>`:
   - Bogate gradienty liniowe i radialne (`linearGradient`, `radialGradient`) budujące niebo, poświatę księżyca/słońca, mgłę i głębię,
   - Wyraziste plany krajobrazowe lub architektoniczne (np. góry, morze, zamek, wieże, arkady, okno, las, sylwetki postaci, korona, róża, gwiazdy, świetliki — zależnie od tematu!),
   - Centralny rejon kompozycji zachowaj czytelny pod typografię okładkową, z silnym, nastrojowym motywem symbolicznym lub sylwetkowym.
4. Dobierz szlachetną, profesjonalną paletę barw wydawniczych i zwróć również pasujące kolory HEX (`suggested_bg_start`, `suggested_bg_end`, `suggested_accent`).
"""

    svg_res = await generate_structured(
        project_id=project_id,
        model=model,
        system_instruction=sys_inst,
        prompt=prompt,
        response_schema=CoverSvgArtOutput,
        temperature=0.85,
    )

    clean_svg = _sanitize_svg(svg_res.svg_markup)
    return {
        "mode": "svg_ai",
        "background_svg": clean_svg,
        "background_image_data_url": "",
        "suggested_bg_start": svg_res.suggested_bg_start,
        "suggested_bg_end": svg_res.suggested_bg_end,
        "suggested_accent": svg_res.suggested_accent,
    }


def save_cover_design_and_png(
    project_id: str,
    cover_design: CoverDesign,
    rendered_png_data_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Zapisuje konfigurację okładki/strony tytułowej w SQLite oraz wyrenderowany plik PNG (1600x2560) na dysku."""
    if rendered_png_data_url and rendered_png_data_url.startswith("data:image/png;base64,"):
        b64_part = rendered_png_data_url.split(",", 1)[1]
        png_bytes = base64.b64decode(b64_part)
        cover_path = get_cover_png_path(project_id)
        cover_path.write_bytes(png_bytes)

    with get_conn() as conn:
        conn.execute(
            "UPDATE projects SET cover_design_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(cover_design.model_dump(), ensure_ascii=False), utc_now_iso(), project_id),
        )
    return get_project_full(project_id) or {}
