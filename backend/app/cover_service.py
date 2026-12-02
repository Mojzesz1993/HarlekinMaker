"""Serwis Kreatora Okładki i Strony Tytułowej: generowanie copywritingu wydawniczego oraz ilustracji AI z wbudowanym silnikiem proceduralnym odpornym na przeciążenia 503."""

import asyncio
import base64
import json
import logging
import math
import random
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from google.genai import types

from .database import get_conn, get_cover_png_path, get_project_full, get_settings, utc_now_iso
from .gemini_service import _build_client, _record_usage, generate_structured
from .schemas import CoverCopyGenerationOutput, CoverDesign, CoverSvgArtOutput

logger = logging.getLogger("harlekin.cover")

RASTER_IMAGE_MODELS = [
    "gemini-3.1-flash-lite-image",
    "gemini-nano-banana-2.1",
]

_raster_unavailable_until: float = 0.0


def _sanitize_svg(svg_raw: str) -> str:
    svg = svg_raw.strip()
    match = re.search(r"<svg[\s\S]*?</svg>", svg, flags=re.IGNORECASE)
    if match:
        svg = match.group(0)
    svg = re.sub(r"<script[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"<text[\s\S]*?</text>", "", svg, flags=re.IGNORECASE)
    if "xmlns=" not in svg:
        svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return svg


def _detect_visual_theme(project: Dict[str, Any], art_prompt: str) -> Tuple[str, str, str, str]:
    """Rozpoznaje motyw przewodni i dobiera szlachetną paletę (theme_id, bg_start, bg_end, accent)."""
    combined = f"{project.get('title', '')} {project.get('parameters', {}).get('genre', '')} {project.get('topic', '')} {art_prompt}".lower()

    if any(k in combined for k in ["król", "koron", "popioł", "popiół", "kłów", "kły", "tron", "dwór", "zamek", "miecz", "smok", "fantasy", "romantasy", "wilk"]):
        return ("royal_dark_fantasy", "#2d0b1e", "#07050c", "#eab308")
    if any(k in combined for k in ["morz", "wysp", "plaż", "winnic", "sycyl", "włosk", "słońc", "lato", "jacht", "zatok"]):
        return ("coastal_sunset", "#6c2414", "#0e0c18", "#fbbf24")
    if any(k in combined for k in ["zbrodn", "morder", "thriller", "kryminał", "śledztw", "mgł", "cień", "cieni", "noir", "noc"]):
        return ("noir_mystery", "#17253b", "#04070f", "#e11d48")
    if any(k in combined for k in ["kosmos", "planet", "gwiazd", "stat", "sci-fi", "galakty"]):
        return ("cosmic_opera", "#19133d", "#04030c", "#38bdf8")
    return ("romantic_elegance", "#480b22", "#0b050e", "#f59e0b")


def _generate_procedural_cover_svg(project: Dict[str, Any], art_prompt: str) -> Dict[str, Any]:
    """Bogaty lokalny silnik ilustracji wektorowej SVG — tworzy unikalną, wielowarstwową grafikę nawet podczas awarii 503 API."""
    rng = random.Random(time.time_ns())
    theme_id, bg_start, bg_end, accent = _detect_visual_theme(project, art_prompt)

    # Gwiazdy i świetliste drobiny popiołu / złota
    particles: List[str] = []
    for _ in range(75):
        cx = rng.randint(30, 770)
        cy = rng.randint(40, 1220)
        r = round(rng.uniform(0.8, 3.6), 1)
        op = round(rng.uniform(0.15, 0.85), 2)
        col = accent if rng.random() < 0.55 else "#ffffff"
        particles.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{col}" opacity="{op}"/>')

    # Warstwowe pasma górskie / mglistego horyzontu
    def mountain_path(base_y: int, amp: int, steps: int, fill: str, op: float) -> str:
        pts = [f"M 0 1280 L 0 {base_y}"]
        for i in range(1, steps + 1):
            x = int(800 * i / steps)
            y = base_y + rng.randint(-amp, amp)
            pts.append(f"L {x} {y}")
        pts.append("L 800 1280 Z")
        return f'<path d="{" ".join(pts)}" fill="{fill}" opacity="{op}"/>'

    moon_x = rng.randint(340, 460)
    moon_y = rng.randint(300, 410)
    moon_r = rng.randint(125, 175)

    center_motif = ""
    if theme_id == "royal_dark_fantasy":
        # Gotyckie iglice zamku na skale + świetlista korona/emblemat w poświacie księżyca
        center_motif = f"""
        <g opacity="0.92">
          <!-- Poświata za koroną -->
          <circle cx="400" cy="560" r="190" fill="url(#accentGlow)" opacity="0.55"/>
          <!-- Stylizowana korona i sztylet/promienie -->
          <path d="M275 610 L295 495 L350 560 L400 455 L450 560 L505 495 L525 610 Z"
                fill="none" stroke="{accent}" stroke-width="4.5" opacity="0.72"/>
          <path d="M288 625 L512 625" stroke="{accent}" stroke-width="3" opacity="0.65"/>
          <!-- Sylwetka strzelistej twierdzy w oddali -->
          <path d="M310 980 L310 835 L330 790 L350 835 L350 860 L380 860 L380 755 L400 695 L420 755 L420 860 L450 860 L450 825 L470 780 L490 825 L490 980 Z"
                fill="#07040b" opacity="0.9"/>
          <!-- Ciernie / pnącza po bokach -->
          <path d="M90 1180 Q 180 920 120 680 T 170 220" fill="none" stroke="{accent}" stroke-width="2" opacity="0.22"/>
          <path d="M710 1180 Q 620 920 680 680 T 630 220" fill="none" stroke="{accent}" stroke-width="2" opacity="0.22"/>
        </g>
        """
    elif theme_id == "coastal_sunset":
        # Zachodzące słońce odbite w falach zatoki + cyprysy i arkada
        lines_water = "\n".join(
            f'<ellipse cx="{moon_x + rng.randint(-25, 25)}" cy="{850 + i * 24}" rx="{max(18, 150 - i * 8)}" ry="3.2" fill="{accent}" opacity="{round(0.55 - i * 0.03, 2)}"/>'
            for i in range(14)
        )
        center_motif = f"""
        <rect x="0" y="820" width="800" height="460" fill="url(#seaGrad)" opacity="0.88"/>
        {lines_water}
        """
    elif theme_id == "noir_mystery":
        # Smugi światła latarni we mgle i geometryczne cienie
        center_motif = f"""
        <polygon points="{moon_x},280 120,1280 680,1280" fill="url(#accentGlow)" opacity="0.28"/>
        <circle cx="{moon_x}" cy="280" r="18" fill="{accent}" opacity="0.85"/>
        """
    else:
        # Romantyczna rozeta świetlna i subtelne płatki
        petals = "\n".join(
            f'<ellipse cx="400" cy="560" rx="46" ry="175" transform="rotate({deg} 400 560)" fill="none" stroke="{accent}" stroke-width="1.8" opacity="0.28"/>'
            for deg in range(0, 180, 30)
        )
        center_motif = f"""
        <circle cx="400" cy="560" r="210" fill="url(#accentGlow)" opacity="0.45"/>
        {petals}
        """

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 1280" width="800" height="1280">
  <defs>
    <linearGradient id="skyGrad" x1="0" y1="0" x2="0.2" y2="1">
      <stop offset="0%" stop-color="{bg_start}"/>
      <stop offset="55%" stop-color="#15091d"/>
      <stop offset="100%" stop-color="{bg_end}"/>
    </linearGradient>
    <radialGradient id="moonGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fff7ed" stop-opacity="0.85"/>
      <stop offset="35%" stop-color="{accent}" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="{bg_start}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="accentGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{bg_end}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="seaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#291224"/>
      <stop offset="100%" stop-color="{bg_end}"/>
    </linearGradient>
    <linearGradient id="mistGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="{accent}" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{bg_end}" stop-opacity="0.95"/>
    </linearGradient>
  </defs>

  <rect width="800" height="1280" fill="url(#skyGrad)"/>
  <circle cx="{moon_x}" cy="{moon_y}" r="{moon_r * 2.1}" fill="url(#moonGlow)"/>
  <circle cx="{moon_x}" cy="{moon_y}" r="{moon_r}" fill="#fffbeb" opacity="0.16"/>

  <g>{"".join(particles)}</g>

  {mountain_path(880, 55, 9, "#1c0d24", 0.65)}
  {center_motif}
  {mountain_path(965, 45, 11, "#110818", 0.85)}
  {mountain_path(1060, 35, 13, bg_end, 0.96)}
  <rect x="0" y="760" width="800" height="520" fill="url(#mistGrad)"/>
</svg>"""

    return {
        "mode": "procedural_fallback",
        "background_svg": svg,
        "background_image_data_url": "",
        "suggested_bg_start": bg_start,
        "suggested_bg_end": bg_end,
        "suggested_accent": accent,
        "notice": "Serwery Google Gemini zgłaszają obecnie przeciążenie (503 High Demand) — wygenerowano nastrojową ilustrację wektorową dopasowaną do klimatu powieści przez wbudowany silnik lokalny (możesz klikać ponownie, aby losować kolejne warianty kompozycji).",
    }


def _generate_fallback_cover_copy(project: Dict[str, Any]) -> Dict[str, Any]:
    params = project.get("parameters") or {}
    genre = params.get("genre") or "Powieść"
    logline = (project.get("logline") or project.get("topic") or "").strip()
    return {
        "author_pen_name_suggestion": "Klara Vane" if not project["target_language"].lower().startswith("pol") else "Julia Kord",
        "series_name_suggestion": f"KOLEKCJA: {genre.upper()}",
        "tagline": (logline.split(".")[0][:95] + ".") if logline else "Historia, o której nie sposób zapomnieć.",
        "blurb": logline or project.get("topic", ""),
        "dedication": "Dla tych, którzy nie boją się podążać własną drogą — nawet przez najgłębszy cień.",
        "epigraph_text": "Z popiołów dawnych przysiąg rodzi się najsilniejszy płomień.",
        "epigraph_author": "Kroniki Dawnego Świata",
        "art_prompt_suggestion": f"Nastrojowa ilustracja okładkowa w klimacie {genre}: {project['title']}",
        "notice": "Serwery Google Gemini zgłaszają chwilowe przeciążenie (503) — podstawiono wstępny szkic tekstów wydawniczych na bazie Twojego projektu.",
    }


async def generate_cover_copy(project_id: str) -> Dict[str, Any]:
    """Generuje komplet materiałów wydawniczych na okładkę i karty tytułowe powieści (z awaryjnym szkicem przy 503)."""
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

    try:
        res = await generate_structured(
            project_id=project_id,
            model=model,
            system_instruction=sys_inst,
            prompt=prompt,
            response_schema=CoverCopyGenerationOutput,
            temperature=0.8,
            interactive_fast=True,
        )
        return res.model_dump()
    except Exception as exc:
        logger.warning("Przełączam na lokalny szkic tekstów okładkowych z powodu błędu API: %s", exc)
        return _generate_fallback_cover_copy(project)


async def _try_raster_cover_image(project_id: str, visual_prompt: str) -> Optional[str]:
    global _raster_unavailable_until
    if time.time() < _raster_unavailable_until:
        return None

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
            err_s = str(exc)
            logger.info("Model obrazkowy %s niedostępny (%s).", img_model, err_s[:120])
            if "429" in err_s or "RESOURCE_EXHAUSTED" in err_s or "503" in err_s:
                _raster_unavailable_until = time.time() + 600
                break
    return None


async def generate_cover_artwork(
    project_id: str,
    custom_art_prompt: str = "",
    prefer_raster: bool = True,
) -> Dict[str, Any]:
    """Generuje ilustrację okładki: próbuje Gemini Image -> Gemini SVG -> wbudowany silnik proceduralny przy 503."""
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

    settings = get_settings()
    model = settings["planning_model"]

    sys_inst = (
        "Jesteś wybitnym ilustratorem okładek książkowych specjalizującym się w nastrojowej, wielowarstwowej grafice wektorowej SVG "
        "(w stylu współczesnego plakatu literackiego i ilustrowanych okładek Romantasy/Thriller/Harlekin)."
    )

    prompt = f"""Stwórz bogatą, wielowarstwową, artystyczną ilustrację tła okładki w formacie SVG (`viewBox="0 0 800 1280"`) dla powieści:
- Tytuł: {project['title']}
- Gatunek: {params.get('genre', '')}
- Klimat: {params.get('climate', '')}
- Wizja sceny / symbolika: {visual_desc}
- Świat / lokacje: {', '.join(l.get('name', '') for l in (bible.get('locations') or [])[:3])}

ZASADY PROJEKTOWANIA SVG:
1. Zwróć poprawny kod `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 1280" width="800" height="1280">...</svg>`.
2. CAŁKOWITY ZAKAZ używania znaczników `<text>` i liter!
3. Zbuduj głębię z co najmniej 6–10 warstw (`linearGradient`, `radialGradient`, plany krajobrazowe/architektoniczne, symbol centralny).
4. Zwróć również pasujące kolory HEX (`suggested_bg_start`, `suggested_bg_end`, `suggested_accent`).
"""

    try:
        svg_res = await generate_structured(
            project_id=project_id,
            model=model,
            system_instruction=sys_inst,
            prompt=prompt,
            response_schema=CoverSvgArtOutput,
            temperature=0.85,
            interactive_fast=True,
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
    except Exception as exc:
        logger.warning("Gemini API chwilowo niedostępne (503) — używam silnika proceduralnej ilustracji okładkowej: %s", exc)
        return _generate_procedural_cover_svg(project, visual_desc)


def save_cover_design_and_png(
    project_id: str,
    cover_design: CoverDesign,
    rendered_png_data_url: Optional[str] = None,
) -> Dict[str, Any]:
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
