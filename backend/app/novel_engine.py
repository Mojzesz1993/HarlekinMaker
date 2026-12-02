"""Główny silnik powieści HarlekinMaker: Etap 1 (Spis i Biblia), Etap 2 (Konspekt Scen), Etap 3 (Autopilot, Pamięć Krocząca, Auto-Expand, Redakcja)."""

import asyncio
import json
import logging
import uuid
from typing import Any, Dict, List, Optional, Set

from .database import (
    count_words,
    get_conn,
    get_project_full,
    get_settings,
    set_project_job,
    utc_now_iso,
)
from .gemini_service import generate_prose, generate_structured
from .presets import (
    ANTI_CLICHE_RULES,
    CHARS_PER_MANUSCRIPT_PAGE,
    ENDING_OPTIONS,
    POV_OPTIONS,
    TENSE_OPTIONS,
)
from .schemas import (
    BatchOutlineGenerationOutput,
    GeneratedChapterScenesBlock,
    MemoryUpdateOutput,
    RollingMemoryState,
    TocAndBibleGenerationOutput,
)

logger = logging.getLogger("harlekin.engine")

# Rejestr aktywnych zadań asynchronicznych i flag zatrzymania Autopilota
_active_tasks: Dict[str, asyncio.Task] = {}
_pause_requested: Set[str] = set()


def is_project_busy(project_id: str) -> bool:
    t = _active_tasks.get(project_id)
    return bool(t and not t.done())


def request_pause(project_id: str) -> None:
    _pause_requested.add(project_id)


def launch_project_task(project_id: str, coro) -> None:
    if is_project_busy(project_id):
        raise RuntimeError("Dla tego projektu trwa już aktywne zadanie AI w tle.")
    _pause_requested.discard(project_id)
    task = asyncio.create_task(coro)
    _active_tasks[project_id] = task

    def _cleanup(_t: asyncio.Task):
        _active_tasks.pop(project_id, None)
        _pause_requested.discard(project_id)

    task.add_done_callback(_cleanup)


# --- Pomocnicze formatowanie wytycznych i parametrów ---

def _lookup_label(options: List[Dict[str, str]], item_id: str, key: str = "prompt_desc") -> str:
    for opt in options:
        if opt["id"] == item_id:
            return opt.get(key) or opt.get("label") or item_id
    return item_id


def _spice_guidance(spice: int) -> str:
    if spice <= 1:
        return "Poziom 0-1/10 (Czysty / subtelny): Całkowity brak scen erotycznych; skupienie wyłącznie na więzi emocjonalnej, spojrzeniach i rozmowie."
    if spice <= 3:
        return "Poziom 2-3/10 (Delikatny): Zmysłowe napięcie, pocałunki, bliskość, lecz sceny intymne kończą się dyskretnie ('fade to black')."
    if spice <= 6:
        return "Poziom 4-6/10 (Zmysłowy romans): Wyraźna chemia fizyczna i emocjonalne sceny miłosne opisane plastycznym, eleganckim językiem bez dosadności."
    if spice <= 8:
        return "Poziom 7-8/10 (Gorący współczesny romans): Otwarte, rozbudowane i namiętne sceny intymne stanowiące ważny element relacji bohaterów, pisane ze smakiem literackim."
    return "Poziom 9-10/10 (Bardzo wysoka pikantność): Odważne, intensywne i szczegółowe sceny erotyczne silnie splecione z psychologią i pożądaniem bohaterów, bez wulgarnego kiczu."


def _format_parameters_block(project: Dict[str, Any]) -> str:
    p = project.get("parameters", {})
    pov_desc = _lookup_label(POV_OPTIONS, p.get("pov", "dual_pov_1st"))
    tense_desc = _lookup_label(TENSE_OPTIONS, p.get("tense", "past"))
    ending_desc = _lookup_label(ENDING_OPTIONS, p.get("ending_type", "hea"), key="label")

    tropes = ", ".join(p.get("tropes") or []) or "brak narzuconych"
    custom_sliders = p.get("custom_sliders") or []
    custom_str = (
        "\n".join(f"  - {cs['name']}: {cs['value']}/10" for cs in custom_sliders)
        if custom_sliders
        else "  - brak"
    )

    return f"""PARAMETRY ARTYSTYCZNE I GATUNKOWE POWIEŚCI:
- Temat / Pomysł wyjściowy użytkownika: {project['topic']}
- Docelowa objętość całkowita: {project['target_pages']} znormalizowanych stron maszynopisu ({project['target_pages'] * CHARS_PER_MANUSCRIPT_PAGE:,} znaków ze spacjami)
- Gatunek: {p.get('genre', 'Romans współczesny')}
- Klimat i atmosfera: {p.get('climate', '')}
- Perspektywa narracji (POV): {pov_desc}
- Czas narracji: {tense_desc}
- Styl języka: {p.get('style', '')}
- Typ zakończenia powieści: {ending_desc}
- Natężenie cech (skala 0-10):
  - Romantyczność (wątek miłosny): {p.get('romance', 8)}/10
  - Pikantność / erotyzm (Spice): {p.get('spice', 5)}/10 -> {_spice_guidance(int(p.get('spice', 5)))}
  - Przygodowość i akcja: {p.get('adventure', 5)}/10
  - Tajemnica i intryga: {p.get('mystery', 5)}/10
  - Mroczność i dramatyzm: {p.get('darkness', 3)}/10
  - Humor i lekkość: {p.get('humor', 5)}/10
  - Tempo fabuły (0=powolny slow-burn, 10=błyskawiczne): {p.get('pacing', 5)}/10
  - Proporcja dialogów do opisów (0=opisowo, 5=równowaga, 10=dużo dialogów): {p.get('dialogue_ratio', 6)}/10
- Wybrane motywy (tropes): {tropes}
- Dodatkowe parametry własne użytkownika:
{custom_str}
- Dodatkowe wytyczne autorskie: {p.get('additional_notes') or 'brak'}
""".strip()


def _planning_language_instruction(project: Dict[str, Any]) -> str:
    lang = project["target_language"]
    is_pl = lang.lower().startswith("pol")
    if not is_pl and project.get("outline_in_polish"):
        return (
            f"JĘZYK PROJEKTU: Docelowa powieść będzie pisana w języku: {lang}. "
            f"Tytuł powieści, podtytuł, tytuły rozdziałów oraz imiona bohaterów i nazwy miejsc dopasuj naturalnie do języka {lang} (oraz realiów świata). "
            f"Natomiast opisy robocze w Biblii Powieści, streszczenia rozdziałów i opisy scen w konspekcie pisz PO POLSKU, aby autor mógł wygodnie redagować plan."
        )
    return (
        f"JĘZYK PROJEKTU: Wszystkie elementy (tytuł, Biblia Powieści, tytuły rozdziałów, streszczenia i konspekt scen) "
        f"pisz w pełni naturalnie i poprawnie w języku: {lang}."
    )


def _format_story_bible(bible: Dict[str, Any]) -> str:
    if not bible:
        return "Brak Biblii Powieści."
    parts = [
        f"Główna oś konfliktu i łuk fabularny: {bible.get('main_conflict_and_arc', '')}",
        f"Świat przedstawiony i zasady: {bible.get('world_and_rules', '')}",
        f"Wytyczne stylistyczne: {bible.get('style_guide', '')}",
        "\nBOHATEROWIE:",
    ]
    for c in bible.get("characters", []):
        parts.append(
            f"- {c.get('name')} ({c.get('role')}, wiek: {c.get('age')}):\n"
            f"  Wygląd: {c.get('appearance')}\n"
            f"  Charakter: {c.get('personality')}\n"
            f"  Przeszłość/Sekret: {c.get('backstory_and_secret')}\n"
            f"  Cel i motywacja: {c.get('motivation_and_goal')}\n"
            f"  Przemiana (arc): {c.get('arc')}\n"
            f"  Sposób mówienia: {c.get('speech_style')}"
        )
    if bible.get("relationships"):
        parts.append("\nRELACJE MIĘDZY POSTACIAMI:")
        for r in bible.get("relationships", []):
            parts.append(f"- {r.get('characters')}: {r.get('dynamic')} | Ewolucja: {r.get('evolution')}")
    if bible.get("locations"):
        parts.append("\nKLUCZOWE LOKACJE:")
        for loc in bible.get("locations", []):
            parts.append(f"- {loc.get('name')}: {loc.get('atmosphere_and_details')} ({loc.get('significance')})")
    return "\n".join(parts)


def _normalize_pages(items: List[Any], target_total: float) -> None:
    if not items:
        return
    raw_sum = sum(max(1.0, float(getattr(x, "target_pages", 1.0))) for x in items)
    factor = target_total / raw_sum if raw_sum > 0 else 1.0
    running = 0.0
    for idx, item in enumerate(items):
        if idx == len(items) - 1:
            val = round(max(1.5, target_total - running), 1)
        else:
            val = round(max(1.5, float(item.target_pages) * factor), 1)
            running += val
        item.target_pages = val


# ==============================================================================
# ETAP 1: SPIS TREŚCI + BIBLIA POWIEŚCI
# ==============================================================================

async def generate_toc_and_bible_task(project_id: str) -> None:
    try:
        project = get_project_full(project_id)
        if not project:
            return
        settings = get_settings()
        model = settings["planning_model"]

        target_pages = int(project["target_pages"])
        rec_chapters = max(20, min(46, round(target_pages / 13.5)))

        set_project_job(
            project_id,
            "generating_toc",
            f"Projektowanie architektury fabuły, Biblii Powieści i {rec_chapters} rozdziałów ({target_pages} stron)...",
            progress=15.0,
        )

        sys_inst = (
            "Jesteś wybitnym architektem bestsellerowych powieści i redaktorem prowadzącym. "
            "Projektujesz pełnowymiarową, wielowątkową powieść o idealnej dramaturgii trzech aktów, "
            "głębokiej psychologii postaci, wiarygodnych motywacjach i satysfakcjonującym tempie."
        )

        prompt = f"""Zaprojektuj kompletną architekturę powieści, Biblię Powieści oraz Spis Treści.

{_planning_language_instruction(project)}

{_format_parameters_block(project)}

WYMAGANIA STRUKTURALNE:
1. Zaplanuj około {rec_chapters} rozdziałów (dopuszczalny przedział: {rec_chapters - 3} do {rec_chapters + 4}), tak aby suma `target_pages` wszystkich rozdziałów wynosiła dokładnie {target_pages} stron maszynopisu (średnio 11–16 stron na rozdział).
2. Fabuła MUSI mieć wystarczająco dużo substancji, podwątków, komplikacji, sekretów, konfrontacji i momentów oddechu, aby naturalnie wypełnić {target_pages} stron maszynopisu bez lania wody i bez powtarzania tej samej kłótni w kółko.
3. W Biblii Powieści stwórz pełnokrwistych bohaterów głównych i wyraziste postacie drugoplanowe (minimum 5–8 postaci), precyzyjne relacje oraz namacalne, zmysłowe lokacje.
4. Każdy rozdział w spisie treści musi mieć intrygujący tytuł, konkretny zarys wydarzeń (3–5 zdań: co dokładnie się wydarzy, a nie ogólniki!) oraz wyraźny punkt zwrotny (`turning_point`).
"""

        result = await generate_structured(
            project_id=project_id,
            model=model,
            system_instruction=sys_inst,
            prompt=prompt,
            response_schema=TocAndBibleGenerationOutput,
            temperature=0.8,
        )

        _normalize_pages(result.chapters, float(target_pages))

        now = utc_now_iso()
        with get_conn() as conn:
            conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM chapters WHERE project_id = ?", (project_id,))
            conn.execute(
                """
                UPDATE projects
                SET title = ?, subtitle = ?, logline = ?, story_bible_json = ?,
                    stage = 'toc_draft', updated_at = ?
                WHERE id = ?
                """,
                (
                    result.title.strip(),
                    result.subtitle.strip(),
                    result.logline.strip(),
                    json.dumps(result.story_bible.model_dump(), ensure_ascii=False),
                    now,
                    project_id,
                ),
            )
            for idx, ch in enumerate(result.chapters, start=1):
                conn.execute(
                    """
                    INSERT INTO chapters (id, project_id, chapter_number, title, summary, turning_point, target_pages)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        project_id,
                        idx,
                        ch.title.strip(),
                        ch.summary.strip(),
                        ch.turning_point.strip(),
                        ch.target_pages,
                    ),
                )

        set_project_job(project_id, "idle", "Spis treści i Biblia Powieści gotowe do przeglądu.", progress=100.0)
    except Exception as exc:
        logger.exception("Błąd podczas generowania Spisu Treści: %s", exc)
        set_project_job(project_id, "error", "Wystąpił błąd podczas generowania Spisu Treści.", error=str(exc))


async def revise_toc_and_bible_task(project_id: str, instructions: str, chapter_id: Optional[str] = None) -> None:
    try:
        project = get_project_full(project_id)
        if not project:
            return
        settings = get_settings()
        model = settings["planning_model"]

        scope_note = "dotyczą całego planu powieści i Biblii Powieści."
        if chapter_id:
            target_ch = next((c for c in project["chapters"] if c["id"] == chapter_id), None)
            if target_ch:
                scope_note = (
                    f"dotyczą przede wszystkim ROZDZIAŁU {target_ch['chapter_number']} ('{target_ch['title']}'). "
                    f"Zmień ten rozdział zgodnie z uwagą i zaktualizuj ewentualne konsekwencje w sąsiednich rozdziałach lub Biblii Powieści, "
                    f"zachowując bez niepotrzebnych zmian pozostałą część planu."
                )

        set_project_job(project_id, "revising_toc", "Wdrażanie Twoich uwag do Spisu Treści i Biblii Powieści...", progress=25.0)

        current_toc_text = "\n".join(
            f"Rozdział {c['chapter_number']}: {c['title']} ({c['target_pages']} str.)\n  Zarys: {c['summary']}\n  Punkt zwrotny: {c['turning_point']}"
            for c in project["chapters"]
        )

        sys_inst = (
            "Jesteś redaktorem prowadzącym powieści. Precyzyjnie wdrażasz uwagi autora do istniejącego "
            "Spisu Treści oraz Biblii Powieści, dbając o 100% spójności przyczynowo-skutkowej całej fabuły."
        )

        prompt = f"""Zaktualizuj projekt powieści zgodnie z uwagami autora (uwagi mogą być napisane po polsku lub w innym języku — zastosuj je z zachowaniem docelowego języka projektu).

{_planning_language_instruction(project)}

{_format_parameters_block(project)}

AKTUALNY TYTUŁ: {project['title']} ({project.get('subtitle', '')})
LOGLINE: {project.get('logline', '')}

AKTUALNA BIBLIA POWIEŚCI:
{_format_story_bible(project.get('story_bible', {}))}

AKTUALNY SPIS TREŚCI:
{current_toc_text}

UWAGI AUTORA DO WDROŻENIA ({scope_note}):
\"\"\"{instructions}\"\"\"

Zwróć zaktualizowany obiekt zawierający tytuł, podtytuł, logline, spójną Biblię Powieści oraz pełną listę rozdziałów sumującą się do {project['target_pages']} stron maszynopisu.
"""

        result = await generate_structured(
            project_id=project_id,
            model=model,
            system_instruction=sys_inst,
            prompt=prompt,
            response_schema=TocAndBibleGenerationOutput,
            temperature=0.7,
        )

        _normalize_pages(result.chapters, float(project["target_pages"]))

        now = utc_now_iso()
        with get_conn() as conn:
            conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))
            conn.execute("DELETE FROM chapters WHERE project_id = ?", (project_id,))
            conn.execute(
                """
                UPDATE projects
                SET title = ?, subtitle = ?, logline = ?, story_bible_json = ?,
                    stage = 'toc_draft', updated_at = ?
                WHERE id = ?
                """,
                (
                    result.title.strip(),
                    result.subtitle.strip(),
                    result.logline.strip(),
                    json.dumps(result.story_bible.model_dump(), ensure_ascii=False),
                    now,
                    project_id,
                ),
            )
            for idx, ch in enumerate(result.chapters, start=1):
                conn.execute(
                    """
                    INSERT INTO chapters (id, project_id, chapter_number, title, summary, turning_point, target_pages)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        project_id,
                        idx,
                        ch.title.strip(),
                        ch.summary.strip(),
                        ch.turning_point.strip(),
                        ch.target_pages,
                    ),
                )

        set_project_job(project_id, "idle", "Uwagi zostały wdrożone do Spisu Treści i Biblii Powieści.", progress=100.0)
    except Exception as exc:
        logger.exception("Błąd korekty Spisu Treści: %s", exc)
        set_project_job(project_id, "error", "Nie udało się wdrożyć uwag do Spisu Treści.", error=str(exc))


# ==============================================================================
# ETAP 2: SZCZEGÓŁOWY KONSPEKT SCEN
# ==============================================================================

async def generate_detailed_outline_task(project_id: str) -> None:
    try:
        project = get_project_full(project_id)
        if not project:
            return
        chapters = project.get("chapters", [])
        if not chapters:
            raise ValueError("Brak rozdziałów w spisie treści — najpierw wygeneruj Spis Treści.")

        settings = get_settings()
        model = settings["planning_model"]

        # Wyczyść poprzednie sceny przed pełnym generowaniem konspektu
        with get_conn() as conn:
            conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))

        full_toc_overview = "\n".join(
            f"Rozdział {c['chapter_number']}: {c['title']} ({c['target_pages']} str.) — {c['summary']} [Zwrot: {c['turning_point']}]"
            for c in chapters
        )

        batch_size = 5
        total_chapters = len(chapters)
        previous_ending_context = "Początek powieści — otwarcie historii."

        sys_inst = (
            "Jesteś mistrzem konstrukcji scen powieściowych. Rozbijasz rozdziały na pełne życia, "
            "konkretne sceny z wyraźnym POV, miejscem, konfliktem, dialogowym punktem ciężkości i płynnymi przejściami."
        )

        for start_idx in range(0, total_chapters, batch_size):
            if project_id in _pause_requested:
                set_project_job(project_id, "idle", "Generowanie konspektu zostało przerwane przez użytkownika.")
                return

            batch = chapters[start_idx : start_idx + batch_size]
            first_num = batch[0]["chapter_number"]
            last_num = batch[-1]["chapter_number"]
            pct = round((start_idx / total_chapters) * 100.0, 1)
            set_project_job(
                project_id,
                "generating_outline",
                f"Rozwijanie szczegółowego konspektu scen: rozdziały {first_num}–{last_num} z {total_chapters}...",
                progress=max(5.0, pct),
            )

            batch_specs = []
            for ch in batch:
                rec_scenes = max(3, min(6, round(float(ch["target_pages"]) / 3.6)))
                batch_specs.append(
                    f"- Rozdział {ch['chapter_number']}: '{ch['title']}' | Budżet: {ch['target_pages']} str. -> zaplanuj {rec_scenes} sceny (ok. {round(ch['target_pages']/rec_scenes, 1)} str. każda).\n"
                    f"  Zarys rozdziału: {ch['summary']}\n"
                    f"  Punkt zwrotny na koniec rozdziału: {ch['turning_point']}"
                )

            prompt = f"""Opracuj bardzo szczegółowy konspekt scen dla rozdziałów {first_num}–{last_num} (z {total_chapters}).

{_planning_language_instruction(project)}

{_format_parameters_block(project)}

BIBLIA POWIEŚCI:
{_format_story_bible(project.get('story_bible', {}))}

PEŁNY SPIS TREŚCI CAŁEJ POWIEŚCI (dla kontekstu wyprzedzeń i spójności):
{full_toc_overview}

JAK ZAKOŃCZYŁ SIĘ POPRZEDNI ROZDZIAŁ:
{previous_ending_context}

ROZDZIAŁY DO SZCZEGÓŁOWEGO ROZPISANIA NA SCENY W TYM KROKU:
{chr(10).join(batch_specs)}

WYMAGANIA DLA KAŻDEJ SCENY:
1. Każda scena musi mieć konkretnego bohatera POV (`pov_character`) zgodnego z wybraną perspektywą powieści. Jeśli wybrano Dual POV, przełączaj perspektywę przemyślanie między dwojgiem głównych bohaterów.
2. `synopsis` każdej sceny musi liczyć minimum 4–6 treściwych zdań opisujących konkretne działania, tematy rozmów, odkrycia i mikro-wydarzenia (unikaj ogólników typu "bohaterowie rozmawiają o przeszłości" — napisz, CO konkretnie sobie mówią i co ukrywają!).
3. Nie wybiegaj w żadnej scenie w wydarzenia zaplanowane dla późniejszych rozdziałów!
4. Zadbaj, aby suma `target_pages` scen w rozdziale odpowiadała budżetowi stron danego rozdziału.
"""

            batch_out = await generate_structured(
                project_id=project_id,
                model=model,
                system_instruction=sys_inst,
                prompt=prompt,
                response_schema=BatchOutlineGenerationOutput,
                temperature=0.75,
            )

            by_num: Dict[int, GeneratedChapterScenesBlock] = {
                b.chapter_number: b for b in batch_out.chapters_scenes
            }

            with get_conn() as conn:
                for idx_in_batch, ch in enumerate(batch):
                    block = by_num.get(ch["chapter_number"])
                    if not block and idx_in_batch < len(batch_out.chapters_scenes):
                        block = batch_out.chapters_scenes[idx_in_batch]
                    if not block or not block.scenes:
                        continue

                    _normalize_pages(block.scenes, float(ch["target_pages"]))
                    for sc_idx, sc in enumerate(block.scenes, start=1):
                        conn.execute(
                            """
                            INSERT INTO scenes (
                                id, project_id, chapter_id, scene_number, title, pov_character,
                                setting_and_time, characters_present, synopsis,
                                conflict_and_stakes, emotional_beat_and_hook, target_pages, status
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                            """,
                            (
                                str(uuid.uuid4()),
                                project_id,
                                ch["id"],
                                sc_idx,
                                sc.title.strip(),
                                sc.pov_character.strip(),
                                sc.setting_and_time.strip(),
                                sc.characters_present.strip(),
                                sc.synopsis.strip(),
                                sc.conflict_and_stakes.strip(),
                                sc.emotional_beat_and_hook.strip(),
                                sc.target_pages,
                            ),
                        )
                    last_sc = block.scenes[-1]
                    previous_ending_context = (
                        f"Koniec rozdziału {ch['chapter_number']} ('{ch['title']}'): "
                        f"{last_sc.synopsis} [Haczyk końcowy: {last_sc.emotional_beat_and_hook}]"
                    )

        with get_conn() as conn:
            conn.execute(
                "UPDATE projects SET stage = 'outline_draft', updated_at = ? WHERE id = ?",
                (utc_now_iso(), project_id),
            )

        set_project_job(
            project_id,
            "idle",
            "Szczegółowy konspekt wszystkich rozdziałów i scen jest gotowy do przeglądu i edycji.",
            progress=100.0,
        )
    except Exception as exc:
        logger.exception("Błąd podczas generowania konspektu scen: %s", exc)
        set_project_job(project_id, "error", "Wystąpił błąd podczas tworzenia szczegółowego konspektu.", error=str(exc))


async def revise_outline_task(
    project_id: str,
    instructions: str,
    chapter_id: Optional[str] = None,
) -> None:
    """Przebudowuje konspekt scen dla wybranego rozdziału (lub wszystkich rozdziałów, jeśli nie podano chapter_id)."""
    try:
        project = get_project_full(project_id)
        if not project:
            return
        settings = get_settings()
        model = settings["planning_model"]

        chapters = project.get("chapters", [])
        target_chapters = [c for c in chapters if c["id"] == chapter_id] if chapter_id else chapters
        if not target_chapters:
            raise ValueError("Nie znaleziono wskazanego rozdziału do korekty.")

        full_toc_overview = "\n".join(
            f"Rozdział {c['chapter_number']}: {c['title']} ({c['target_pages']} str.) — {c['summary']}"
            for c in chapters
        )

        sys_inst = (
            "Jesteś redaktorem fabularnym. Modyfikujesz szczegółowy konspekt scen zgodnie z instrukcją autora, "
            "zachowując pełną spójność z Biblią Powieści i sąsiednimi rozdziałami."
        )

        batch_size = 5
        total_targets = len(target_chapters)

        for start_idx in range(0, total_targets, batch_size):
            batch = target_chapters[start_idx : start_idx + batch_size]
            pct = round((start_idx / total_targets) * 100.0, 1)
            set_project_job(
                project_id,
                "revising_outline",
                f"Wdrażanie uwag do konspektu scen (rozdział {batch[0]['chapter_number']})...",
                progress=max(10.0, pct),
            )

            current_scenes_dump = []
            for ch in batch:
                sc_lines = "\n".join(
                    f"  Scena {s['scene_number']}: {s['title']} | POV: {s['pov_character']} | Miejsce: {s['setting_and_time']}\n"
                    f"    Przebieg: {s['synopsis']}\n"
                    f"    Konflikt: {s['conflict_and_stakes']} | Cel/Hook: {s['emotional_beat_and_hook']}"
                    for s in ch.get("scenes", [])
                )
                current_scenes_dump.append(
                    f"ROZDZIAŁ {ch['chapter_number']}: {ch['title']} (budżet: {ch['target_pages']} str.)\n"
                    f"Zarys rozdziału: {ch['summary']}\nObecne sceny:\n{sc_lines}"
                )

            prompt = f"""Zmodyfikuj konspekt scen dla poniższych rozdziałów zgodnie z uwagami autora.

{_planning_language_instruction(project)}

{_format_parameters_block(project)}

BIBLIA POWIEŚCI:
{_format_story_bible(project.get('story_bible', {}))}

KONTEKST SPISU TREŚCI CAŁEJ KSIĄŻKI:
{full_toc_overview}

OBECNY KONSPEKT SCEN DO KOREKTY:
{chr(10).join(current_scenes_dump)}

UWAGI I INSTRUKCJE AUTORA:
\"\"\"{instructions}\"\"\"

Zwróć zaktualizowane bloki scen dla wymienionych rozdziałów, dbając o zachowanie docelowej liczby stron.
"""

            batch_out = await generate_structured(
                project_id=project_id,
                model=model,
                system_instruction=sys_inst,
                prompt=prompt,
                response_schema=BatchOutlineGenerationOutput,
                temperature=0.75,
            )

            by_num = {b.chapter_number: b for b in batch_out.chapters_scenes}
            with get_conn() as conn:
                for idx_in_batch, ch in enumerate(batch):
                    block = by_num.get(ch["chapter_number"])
                    if not block and idx_in_batch < len(batch_out.chapters_scenes):
                        block = batch_out.chapters_scenes[idx_in_batch]
                    if not block or not block.scenes:
                        continue
                    _normalize_pages(block.scenes, float(ch["target_pages"]))
                    conn.execute("DELETE FROM scenes WHERE chapter_id = ?", (ch["id"],))
                    for sc_idx, sc in enumerate(block.scenes, start=1):
                        conn.execute(
                            """
                            INSERT INTO scenes (
                                id, project_id, chapter_id, scene_number, title, pov_character,
                                setting_and_time, characters_present, synopsis,
                                conflict_and_stakes, emotional_beat_and_hook, target_pages, status
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                            """,
                            (
                                str(uuid.uuid4()),
                                project_id,
                                ch["id"],
                                sc_idx,
                                sc.title.strip(),
                                sc.pov_character.strip(),
                                sc.setting_and_time.strip(),
                                sc.characters_present.strip(),
                                sc.synopsis.strip(),
                                sc.conflict_and_stakes.strip(),
                                sc.emotional_beat_and_hook.strip(),
                                sc.target_pages,
                            ),
                        )

        set_project_job(project_id, "idle", "Uwagi do konspektu scen zostały wdrożone.", progress=100.0)
    except Exception as exc:
        logger.exception("Błąd korekty konspektu scen: %s", exc)
        set_project_job(project_id, "error", "Nie udało się wdrożyć uwag do konspektu scen.", error=str(exc))


# ==============================================================================
# ETAP 3: PISANIE TREŚCI, PAMIĘĆ KROCZĄCA, AUTO-EXPAND I SZLIF REDAKTORSKI
# ==============================================================================

def _format_rolling_memory(mem_dict: Dict[str, Any]) -> str:
    mem = RollingMemoryState(**(mem_dict or {}))
    parts = []
    if mem.story_so_far_chronicle:
        parts.append("KRONIKA DOTYCHCZASOWYCH WYDARZEŃ:\n" + "\n".join(f"- {item}" for item in mem.story_so_far_chronicle[-25:]))
    if mem.active_character_states:
        parts.append(f"AKTUALNY STAN BOHATERÓW I WIEDZY:\n{mem.active_character_states}")
    if mem.unresolved_threads:
        parts.append(f"OTWARTE WĄTKI I NAPIĘCIA:\n{mem.unresolved_threads}")
    if mem.recent_events_detail:
        parts.append(f"SZCZEGÓŁY OSTATNICH SCEN:\n{mem.recent_events_detail}")
    return "\n\n".join(parts) if parts else "To jest sam początek powieści (pierwsza scena)."


async def _update_memory_after_scene(
    project_id: str,
    chapter: Dict[str, Any],
    scene: Dict[str, Any],
    written_text: str,
    is_last_scene_in_chapter: bool,
) -> None:
    try:
        project = get_project_full(project_id)
        if not project:
            return
        settings = get_settings()
        mem_model = settings["memory_model"]
        current_mem = RollingMemoryState(**(project.get("rolling_memory") or {}))

        sys_inst = (
            "Jesteś skrupulatnym sekretarzem ciągłości fabularnej (Continuity Editor). "
            "Notujesz wyłącznie konkretne fakty z napisanego tekstu: gdzie kto jest, co powiedziano, "
            "jakie przedmioty/rany/ustalenia się pojawiły i jaki jest stan relacji."
        )
        prompt = f"""Zaktualizuj pamięć ciągłości fabularnej po napisaniu Rozdziału {chapter['chapter_number']}, Sceny {scene['scene_number']} ('{scene['title']}').

DOTYCHCZASOWY STAN BOHATERÓW:
{current_mem.active_character_states or 'Brak (początek książki)'}

DOTYCHCZASOWE OTWARTE WĄTKI:
{current_mem.unresolved_threads or 'Brak'}

WŁAŚNIE NAPISANY TEKST SCENY:
\"\"\"{written_text[-9000:]}\"\"\"
"""
        upd = await generate_structured(
            project_id=project_id,
            model=mem_model,
            system_instruction=sys_inst,
            prompt=prompt,
            response_schema=MemoryUpdateOutput,
            temperature=0.3,
        )

        # Zachowaj ostatnie 3 wpisy szczegółowe
        prev_recent = [x.strip() for x in (current_mem.recent_events_detail or "").split("\n---\n") if x.strip()]
        prev_recent.append(f"[Rozdz. {chapter['chapter_number']}, Scena {scene['scene_number']}]: {upd.recent_scene_summary.strip()}")
        current_mem.recent_events_detail = "\n---\n".join(prev_recent[-3:])
        current_mem.active_character_states = upd.updated_character_states.strip()
        current_mem.updated_unresolved_threads = upd.updated_unresolved_threads.strip() if hasattr(current_mem, "updated_unresolved_threads") else ""
        current_mem.unresolved_threads = upd.updated_unresolved_threads.strip()

        if is_last_scene_in_chapter:
            ch_entry = f"Rozdział {chapter['chapter_number']} ('{chapter['title']}'): {upd.recent_scene_summary.strip()}"
            current_mem.story_so_far_chronicle.append(ch_entry)

        with get_conn() as conn:
            conn.execute(
                "UPDATE projects SET rolling_memory_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(current_mem.model_dump(), ensure_ascii=False), utc_now_iso(), project_id),
            )
            if is_last_scene_in_chapter:
                conn.execute(
                    "UPDATE chapters SET chapter_memory_summary = ? WHERE id = ?",
                    (upd.recent_scene_summary.strip(), chapter["id"]),
                )
    except Exception as exc:
        logger.warning("Nie udało się zaktualizować pamięci kroczącej (kontynuuję pisanie): %s", exc)


async def _write_single_scene_core(
    project_id: str,
    scene_id: str,
    custom_instructions: str = "",
) -> None:
    project = get_project_full(project_id)
    if not project:
        return
    settings = get_settings()
    prose_model = settings["prose_model"]

    # Odszukaj rozdział, bieżącą scenę, poprzednią napisaną scenę oraz następną scenę
    all_pairs = []
    for ch in project["chapters"]:
        for sc in ch.get("scenes", []):
            all_pairs.append((ch, sc))

    target_idx = next((i for i, (_, s) in enumerate(all_pairs) if s["id"] == scene_id), None)
    if target_idx is None:
        raise ValueError("Nie znaleziono wskazanej sceny.")

    chapter, scene = all_pairs[target_idx]
    prev_tail = ""
    if target_idx > 0:
        prev_ch, prev_sc = all_pairs[target_idx - 1]
        if prev_sc.get("content", "").strip():
            prev_tail = (
                f"KOŃCÓWKA POPRZEDNIEJ SCENY (Rozdz. {prev_ch['chapter_number']}, Scena {prev_sc['scene_number']} — zachowaj płynną ciągłość czasu, nastroju i miejsca, nie powtarzając tego co już padło):\n"
                f"\"\"\"{prev_sc['content'].strip()[-2800:]}\"\"\""
            )

    next_preview = "To jest OSTATNIA scena całej powieści — domknij historię satysfakcjonująco zgodnie z wybranym typem zakończenia."
    if target_idx + 1 < len(all_pairs):
        next_ch, next_sc = all_pairs[target_idx + 1]
        next_preview = (
            f"ZAPOWIEDŹ NASTĘPNEJ SCENY (Rozdz. {next_ch['chapter_number']}, Scena {next_sc['scene_number']}: '{next_sc['title']}'): "
            f"{next_sc['synopsis']}\n"
            f"UWAGA KRYTYCZNA: NIE wchodź w wydarzenia z następnej sceny! Zatrzymaj narrację dokładnie na punkcie końcowym bieżącej sceny."
        )

    chapter_scenes_overview = "\n".join(
        f"  {'-> [TERAZ PISZESZ TĘ SCENĘ] ' if s['id'] == scene_id else '   '}Scena {s['scene_number']}: {s['title']} (POV: {s['pov_character']}, {s['target_pages']} str.) — {s['synopsis']}"
        for s in chapter.get("scenes", [])
    )

    target_chars = max(3600, int(round(float(scene["target_pages"]) * CHARS_PER_MANUSCRIPT_PAGE)))
    target_words_est = int(round(target_chars / 6.5))

    with get_conn() as conn:
        conn.execute("UPDATE scenes SET status = 'generating' WHERE id = ?", (scene_id,))
        conn.execute("UPDATE chapters SET is_polished = 0 WHERE id = ?", (chapter["id"],))

    target_lang = project["target_language"]
    sys_inst = f"""Jesteś uznanym pisarzem powieściowym tworzącym bestsellerową literaturę w języku: {target_lang}.
Piszesz wyłącznie czystą, gotową do druku prozę literacką bieżącej sceny — bez żadnych nagłówków typu 'Rozdział X', 'Scena Y', bez komentarzy odautorskich i bez znaczników Markdown.

{ANTI_CLICHE_RULES}
"""

    revision_block = ""
    if custom_instructions.strip():
        existing_excerpt = scene.get("content", "").strip()
        revision_block = (
            f"\nSPECJALNE INSTRUKCJE KOREKTY OD AUTORA DLA TEJ SCENY:\n\"\"\"{custom_instructions.strip()}\"\"\"\n"
            + (f"\nDOTYCHCZASOWA WERSJA SCENY (przepisz ją zgodnie z powyższymi instrukcjami):\n\"\"\"{existing_excerpt}\"\"\"\n" if existing_excerpt else "")
        )

    prompt = f"""Napisz pełną, soczystą literacko treść Sceny {scene['scene_number']} w Rozdziale {chapter['chapter_number']} ('{chapter['title']}').

JĘZYK PROZY (OBOWIĄZKOWY): {target_lang} (cały tekst powieści musi być napisany w 100% w języku {target_lang}!).

{_format_parameters_block(project)}

BIBLIA POWIEŚCI:
{_format_story_bible(project.get('story_bible', {}))}

PAMIĘĆ FABUŁY I STAN BOHATERÓW:
{_format_rolling_memory(project.get('rolling_memory', {}))}

PLAN BIEŻĄCEGO ROZDZIAŁU {chapter['chapter_number']} ('{chapter['title']}'):
{chapter_scenes_overview}

{prev_tail}

SZCZEGÓŁOWY PLAN BIEŻĄCEJ SCENY DO NAPISANIA TERAZ:
- Numer sceny w rozdziale: {scene['scene_number']} z {len(chapter.get('scenes', []))}
- Tytuł roboczy sceny (NIE wypisuj go w tekście): {scene['title']}
- Postać POV (ścisła perspektywa narracji tej sceny): {scene['pov_character']}
- Miejsce i czas akcji: {scene['setting_and_time']}
- Postacie obecne w scenie: {scene['characters_present']}
- Przebieg wydarzeń (rozwiń w pełnowymiarową scenę z dialogami i działaniem): {scene['synopsis']}
- Oś konfliktu i stawka: {scene['conflict_and_stakes']}
- Emocjonalny punkt dojścia i zakończenie sceny: {scene['emotional_beat_and_hook']}

{next_preview}
{revision_block}

WYMAGANA OBJĘTOŚĆ TEJ SCENY:
- Docelowo około {scene['target_pages']} znormalizowanych stron maszynopisu, czyli około {target_chars} znaków ze spacjami (ok. {target_words_est} słów).
- Zadbaj o pełne rozpisanie dialogów, reakcji ciała, detali przestrzeni i wewnętrznego przeżywania postaci POV, aby scena naturalnie osiągnęła zadaną objętość około {target_chars} znaków!
"""

    prose = await generate_prose(
        project_id=project_id,
        model=prose_model,
        system_instruction=sys_inst,
        prompt=prompt,
        temperature=0.85,
        max_output_tokens=16384,
    )

    # Kontrola budżetu stron (Auto-Expand), jeśli scena wyszła krótsza niż 75% docelowej liczby znaków
    min_acceptable_chars = int(target_chars * 0.75)
    if len(prose) < min_acceptable_chars and project_id not in _pause_requested:
        set_project_job(
            project_id,
            project.get("job_status", "writing_autopilot") if project.get("job_status") != "idle" else "writing_autopilot",
            f"Pogłębianie literackie Rozdz. {chapter['chapter_number']} Sceny {scene['scene_number']} ({round(len(prose)/1800, 1)} -> {scene['target_pages']} str.)...",
        )
        expand_prompt = f"""Poniższa scena w języku {target_lang} ma obecnie {len(prose)} znaków ({round(len(prose)/1800, 1)} str. maszynopisu), a jej zaplanowany budżet w strukturze książki to około {target_chars} znaków ({scene['target_pages']} str. maszynopisu).

Rozbuduj i pogłęb tę scenę organicznie od wewnątrz do około {target_chars} znaków ze spacjami:
1. Rozwiń wymiany dialogowe (dodaj naturalne podteksty, zawahania, riposty zgodne z Kartami Postaci).
2. Wzbogać zmysłowy obraz miejsca akcji ({scene['setting_and_time']}), mowę ciała oraz myśli postaci POV ({scene['pov_character']}).
3. NIE dopisuj wydarzeń należących do kolejnej sceny! Punkt końcowy sceny ({scene['emotional_beat_and_hook']}) musi pozostać w tym samym miejscu fabularnym.
4. Zachowaj ten sam język ({target_lang}), czas i perspektywę narracji oraz zwróć kompletny, jednolity tekst całej rozbudowanej sceny bez żadnych komentarzy.

TEKST SCENY DO POGŁĘBIENIA:
\"\"\"{prose}\"\"\"
"""
        expanded = await generate_prose(
            project_id=project_id,
            model=prose_model,
            system_instruction=sys_inst,
            prompt=expand_prompt,
            temperature=0.8,
            max_output_tokens=16384,
        )
        if len(expanded) > len(prose):
            prose = expanded

    c_len = len(prose)
    w_len = count_words(prose)
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE scenes
            SET content = ?, char_count = ?, word_count = ?, status = 'completed'
            WHERE id = ?
            """,
            (prose, c_len, w_len, scene_id),
        )

    is_last_in_ch = scene["scene_number"] == len(chapter.get("scenes", []))
    await _update_memory_after_scene(project_id, chapter, scene, prose, is_last_in_ch)


async def autopilot_writer_task(project_id: str, chapter_id: Optional[str] = None) -> None:
    """Pisze automatycznie wszystkie nieukończone sceny powieści (lub wybranego rozdziału) z obsługą pauzy."""
    try:
        project = get_project_full(project_id)
        if not project:
            return

        with get_conn() as conn:
            if project["stage"] in ("outline_draft", "outline_approved"):
                conn.execute("UPDATE projects SET stage = 'writing', updated_at = ? WHERE id = ?", (utc_now_iso(), project_id))

        while True:
            if project_id in _pause_requested:
                set_project_job(project_id, "paused", "Autopilot wstrzymany przez użytkownika. Możesz wznowić w dowolnej chwili.")
                return

            fresh = get_project_full(project_id)
            if not fresh:
                return

            pending_list = []
            total_scenes = 0
            completed_scenes = 0
            for ch in fresh["chapters"]:
                for sc in ch.get("scenes", []):
                    total_scenes += 1
                    if sc["status"] == "completed" and sc.get("content", "").strip():
                        completed_scenes += 1
                    elif chapter_id is None or ch["id"] == chapter_id:
                        pending_list.append((ch, sc))

            if not pending_list:
                # Sprawdź, czy cała powieść jest już ukończona
                all_done = total_scenes > 0 and completed_scenes == total_scenes
                with get_conn() as conn:
                    if all_done:
                        conn.execute("UPDATE projects SET stage = 'completed', updated_at = ? WHERE id = ?", (utc_now_iso(), project_id))
                msg = (
                    f"Powieść ukończona! Napisano {fresh['stats']['written_pages']} stron maszynopisu ({fresh['stats']['total_words']} słów)."
                    if all_done
                    else "Wybrany rozdział został w całości napisany."
                )
                set_project_job(project_id, "idle", msg, progress=100.0)
                return

            next_ch, next_sc = pending_list[0]
            pct = round((completed_scenes / max(1, total_scenes)) * 100.0, 1)
            set_project_job(
                project_id,
                "writing_autopilot",
                f"Pisanie: Rozdział {next_ch['chapter_number']}/{len(fresh['chapters'])} ('{next_ch['title']}'), Scena {next_sc['scene_number']} — {completed_scenes}/{total_scenes} scen gotowych...",
                progress=pct,
            )

            await _write_single_scene_core(project_id, next_sc["id"])

    except Exception as exc:
        logger.exception("Błąd podczas pracy Autopilota: %s", exc)
        with get_conn() as conn:
            conn.execute("UPDATE scenes SET status = 'error' WHERE project_id = ? AND status = 'generating'", (project_id,))
        set_project_job(
            project_id,
            "error",
            "Autopilot zatrzymał się z powodu błędu API — możesz kliknąć Wznów, aby kontynuować od tej sceny.",
            error=str(exc),
        )


async def write_or_rewrite_scene_task(project_id: str, scene_id: str, instructions: str = "") -> None:
    try:
        project = get_project_full(project_id)
        if not project:
            return
        set_project_job(
            project_id,
            "writing_autopilot",
            "Generowanie / przepisywanie wybranej sceny...",
        )
        await _write_single_scene_core(project_id, scene_id, custom_instructions=instructions)
        set_project_job(project_id, "idle", "Scena została pomyślnie zapisana.", progress=100.0)
    except Exception as exc:
        logger.exception("Błąd podczas pisania pojedynczej sceny: %s", exc)
        with get_conn() as conn:
            conn.execute("UPDATE scenes SET status = 'error' WHERE id = ?", (scene_id,))
        set_project_job(project_id, "error", "Nie udało się wygenerować sceny.", error=str(exc))


async def polish_chapter_task(project_id: str, chapter_id: str) -> None:
    """Szlif redaktorski całego rozdziału: wygładza przejścia między scenami, powtórzenia i rytm języka."""
    try:
        project = get_project_full(project_id)
        if not project:
            return
        chapter = next((c for c in project["chapters"] if c["id"] == chapter_id), None)
        if not chapter:
            raise ValueError("Nie znaleziono rozdziału.")

        scenes = [s for s in chapter.get("scenes", []) if s.get("content", "").strip()]
        if not scenes:
            raise ValueError("Rozdział nie ma jeszcze napisanych scen do redakcji.")

        settings = get_settings()
        prose_model = settings["prose_model"]
        target_lang = project["target_language"]

        sys_inst = f"""Jesteś wybitnym redaktorem literackim i korektorem pracującym w języku: {target_lang}.
Wygładzasz styl, eliminujesz powtórzenia wyrazów i klisze AI, poprawiasz interpunkcję dialogową oraz dbasz o płynne przejścia między sąsiednimi scenami, zachowując pełną objętość tekstu (nie skracaj scen!).

{ANTI_CLICHE_RULES}
"""

        prev_polished_tail = ""
        for idx, sc in enumerate(scenes, start=1):
            if project_id in _pause_requested:
                set_project_job(project_id, "idle", "Szlif redaktorski został przerwany.")
                return

            set_project_job(
                project_id,
                "polishing_chapter",
                f"Szlif redaktorski Rozdziału {chapter['chapter_number']}: scena {idx} z {len(scenes)}...",
                progress=round(((idx - 1) / len(scenes)) * 100.0, 1),
            )

            neighbor_ctx = (
                f"KOŃCÓWKA POPRZEDNIEJ SCENY W TYM ROZDZIALE (zadbaj o płynne przejście i brak powtórzeń tych samych zwrotów na otwarciu):\n\"\"\"{prev_polished_tail}\"\"\"\n"
                if prev_polished_tail
                else "To jest pierwsza scena otwierająca rozdział.\n"
            )

            prompt = f"""Przeprowadź profesjonalną redakcję stylistyczną i językową poniższej sceny (Rozdział {chapter['chapter_number']}: '{chapter['title']}', Scena {sc['scene_number']}, POV: {sc['pov_character']}).

JĘZYK TEKSTU: {target_lang}

{neighbor_ctx}

ZADANIA REDAKTORSKIE:
1. Usuń powtarzające się przymiotniki, manieryzmy i ewentualne klisze AI.
2. Dopracuj naturalność i rytm dialogów oraz poprawną interpunkcję wydawniczą języka {target_lang}.
3. ZACHOWAJ PEŁNĄ DŁUGOŚĆ TEKSTU (minimum {len(sc['content'])} znaków) oraz wszystkie fakty fabularne — nie streszczaj i nie skracaj akapitów!
4. Zwróć wyłącznie czysty, zredagowany tekst sceny bez żadnych komentarzy.

TEKST SCENY DO REDAKCJI:
\"\"\"{sc['content']}\"\"\"
"""
            polished = await generate_prose(
                project_id=project_id,
                model=prose_model,
                system_instruction=sys_inst,
                prompt=prompt,
                temperature=0.65,
                max_output_tokens=16384,
            )

            # Zabezpieczenie przed przypadkowym skróceniem przez model
            if len(polished) >= int(len(sc["content"]) * 0.82):
                prev_polished_tail = polished[-1800:]
                with get_conn() as conn:
                    conn.execute(
                        "UPDATE scenes SET content = ?, char_count = ?, word_count = ? WHERE id = ?",
                        (polished, len(polished), count_words(polished), sc["id"]),
                    )
            else:
                prev_polished_tail = sc["content"][-1800:]

        with get_conn() as conn:
            conn.execute("UPDATE chapters SET is_polished = 1 WHERE id = ?", (chapter_id,))

        set_project_job(
            project_id,
            "idle",
            f"Szlif redaktorski Rozdziału {chapter['chapter_number']} zakończony pomyślnie.",
            progress=100.0,
        )
    except Exception as exc:
        logger.exception("Błąd podczas szlifu redaktorskiego rozdziału: %s", exc)
        set_project_job(project_id, "error", "Nie udało się ukończyć szlifu redaktorskiego.", error=str(exc))
