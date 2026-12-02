"""Główny serwer REST API FastAPI dla aplikacji HarlekinMaker."""

import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import quote

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .cover_service import (
    generate_cover_artwork,
    generate_cover_copy,
    save_cover_design_and_png,
)
from .database import (
    count_words,
    create_project,
    delete_project,
    get_conn,
    get_cover_png_path,
    get_project_full,
    get_settings,
    init_db,
    list_projects,
    set_project_job,
    update_settings,
    utc_now_iso,
)
from .exporter import (
    export_docx,
    export_epub,
    export_markdown,
    export_pdf,
    export_project_backup_json,
    export_txt,
    get_export_filename,
)
from .gemini_service import list_available_models
from .novel_engine import (
    autopilot_writer_task,
    generate_detailed_outline_task,
    generate_toc_and_bible_task,
    is_project_busy,
    launch_project_task,
    polish_chapter_task,
    request_pause,
    revise_outline_task,
    revise_toc_and_bible_task,
    write_or_rewrite_scene_task,
)
from .presets import (
    CHARS_PER_MANUSCRIPT_PAGE,
    ENDING_OPTIONS,
    GENRE_PRESETS,
    POV_OPTIONS,
    SUPPORTED_LANGUAGES,
    TENSE_OPTIONS,
)
from .schemas import (
    AIRevisionRequest,
    CreateProjectRequest,
    GenerateCoverArtRequest,
    SaveChapterScenesRequest,
    SaveChaptersRequest,
    SaveCoverRequest,
    UpdateProjectConfigRequest,
    UpdateSceneContentRequest,
    UpdateSettingsRequest,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="HarlekinMaker API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/meta")
def api_get_meta():
    return {
        "chars_per_page": CHARS_PER_MANUSCRIPT_PAGE,
        "languages": SUPPORTED_LANGUAGES,
        "pov_options": POV_OPTIONS,
        "tense_options": TENSE_OPTIONS,
        "ending_options": ENDING_OPTIONS,
        "genre_presets": GENRE_PRESETS,
    }


@app.get("/api/settings")
def api_get_settings():
    return get_settings()


@app.put("/api/settings")
def api_put_settings(req: UpdateSettingsRequest):
    return update_settings(req.model_dump(exclude_none=True))


@app.get("/api/models")
def api_list_models(api_key: Optional[str] = Query(default=None)):
    return {"models": list_available_models(override_api_key=api_key)}


# --- Projekty ---

@app.get("/api/projects")
def api_list_projects():
    return {"projects": list_projects()}


@app.post("/api/projects")
def api_create_project(req: CreateProjectRequest):
    pid = create_project(
        title=req.title,
        topic=req.topic,
        target_language=req.target_language,
        outline_in_polish=req.outline_in_polish,
        target_pages=req.target_pages,
        parameters=req.parameters.model_dump(),
    )
    return get_project_full(pid)


@app.post("/api/projects/import")
def api_import_project(payload: Dict[str, Any] = Body(...)):
    """Importuje pełną kopię zapasową projektu JSON."""
    new_pid = str(uuid.uuid4())
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, title, subtitle, logline, topic, target_language, outline_in_polish,
                target_pages, stage, parameters_json, story_bible_json, rolling_memory_json,
                cover_design_json, prompt_tokens, completion_tokens, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_pid,
                (payload.get("title") or "Zaimportowana powieść") + " (Kopia)",
                payload.get("subtitle", ""),
                payload.get("logline", ""),
                payload.get("topic", "Zaimportowany projekt"),
                payload.get("target_language", "Polski"),
                1 if payload.get("outline_in_polish") else 0,
                int(payload.get("target_pages", 320)),
                payload.get("stage", "config"),
                json.dumps(payload.get("parameters", {}), ensure_ascii=False),
                json.dumps(payload.get("story_bible", {}), ensure_ascii=False),
                json.dumps(payload.get("rolling_memory", {}), ensure_ascii=False),
                json.dumps(payload.get("cover_design", {}), ensure_ascii=False),
                int(payload.get("prompt_tokens", 0)),
                int(payload.get("completion_tokens", 0)),
                now,
                now,
            ),
        )
        for ch in payload.get("chapters", []):
            new_cid = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO chapters (id, project_id, chapter_number, title, summary, turning_point, target_pages, chapter_memory_summary, is_polished)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_cid,
                    new_pid,
                    int(ch.get("chapter_number", 1)),
                    ch.get("title", ""),
                    ch.get("summary", ""),
                    ch.get("turning_point", ""),
                    float(ch.get("target_pages", 12.0)),
                    ch.get("chapter_memory_summary", ""),
                    1 if ch.get("is_polished") else 0,
                ),
            )
            for sc in ch.get("scenes", []):
                content = sc.get("content", "")
                conn.execute(
                    """
                    INSERT INTO scenes (
                        id, project_id, chapter_id, scene_number, title, pov_character,
                        setting_and_time, characters_present, synopsis, conflict_and_stakes,
                        emotional_beat_and_hook, target_pages, content, char_count, word_count, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        new_pid,
                        new_cid,
                        int(sc.get("scene_number", 1)),
                        sc.get("title", ""),
                        sc.get("pov_character", ""),
                        sc.get("setting_and_time", ""),
                        sc.get("characters_present", ""),
                        sc.get("synopsis", ""),
                        sc.get("conflict_and_stakes", ""),
                        sc.get("emotional_beat_and_hook", ""),
                        float(sc.get("target_pages", 3.5)),
                        content,
                        len(content),
                        count_words(content),
                        "completed" if content.strip() else "pending",
                    ),
                )
    return get_project_full(new_pid)


@app.get("/api/projects/{project_id}")
def api_get_project(project_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    proj["is_busy"] = is_project_busy(project_id)
    return proj


@app.patch("/api/projects/{project_id}")
def api_patch_project(project_id: str, req: UpdateProjectConfigRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")

    updates = []
    params = []
    if req.title is not None:
        updates.append("title = ?")
        params.append(req.title.strip())
    if req.subtitle is not None:
        updates.append("subtitle = ?")
        params.append(req.subtitle.strip())
    if req.logline is not None:
        updates.append("logline = ?")
        params.append(req.logline.strip())
    if req.topic is not None:
        updates.append("topic = ?")
        params.append(req.topic.strip())
    if req.target_language is not None:
        updates.append("target_language = ?")
        params.append(req.target_language.strip())
    if req.outline_in_polish is not None:
        updates.append("outline_in_polish = ?")
        params.append(1 if req.outline_in_polish else 0)
    if req.target_pages is not None:
        updates.append("target_pages = ?")
        params.append(req.target_pages)
    if req.parameters is not None:
        updates.append("parameters_json = ?")
        params.append(json.dumps(req.parameters.model_dump(), ensure_ascii=False))
    if req.story_bible is not None:
        updates.append("story_bible_json = ?")
        params.append(json.dumps(req.story_bible.model_dump(), ensure_ascii=False))

    if updates:
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(project_id)
        with get_conn() as conn:
            conn.execute(f"UPDATE projects SET {', '.join(updates)} WHERE id = ?", tuple(params))

    return get_project_full(project_id)


@app.delete("/api/projects/{project_id}")
def api_delete_project(project_id: str):
    if is_project_busy(project_id):
        request_pause(project_id)
    ok = delete_project(project_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    return {"deleted": True}


# --- Etap 1: Spis treści i Biblia Powieści ---

@app.post("/api/projects/{project_id}/generate-toc")
async def api_generate_toc(project_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        set_project_job(project_id, "generating_toc", "Inicjowanie generowania Spisu Treści i Biblii...", progress=5.0)
        launch_project_task(project_id, generate_toc_and_bible_task(project_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


@app.put("/api/projects/{project_id}/chapters")
def api_save_chapters(project_id: str, req: SaveChaptersRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")

    existing_ids = {c["id"] for c in proj["chapters"]}
    incoming_ids = {c.id for c in req.chapters if c.id and c.id in existing_ids}

    with get_conn() as conn:
        # Usuń rozdziały skasowane przez użytkownika
        for old_id in existing_ids - incoming_ids:
            conn.execute("DELETE FROM chapters WHERE id = ? AND project_id = ?", (old_id, project_id))

        for idx, ch in enumerate(req.chapters, start=1):
            if ch.id and ch.id in existing_ids:
                conn.execute(
                    """
                    UPDATE chapters
                    SET chapter_number = ?, title = ?, summary = ?, turning_point = ?, target_pages = ?
                    WHERE id = ? AND project_id = ?
                    """,
                    (idx, ch.title.strip(), ch.summary.strip(), ch.turning_point.strip(), ch.target_pages, ch.id, project_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO chapters (id, project_id, chapter_number, title, summary, turning_point, target_pages)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (str(uuid.uuid4()), project_id, idx, ch.title.strip(), ch.summary.strip(), ch.turning_point.strip(), ch.target_pages),
                )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (utc_now_iso(), project_id))

    return get_project_full(project_id)


@app.post("/api/projects/{project_id}/revise-toc")
async def api_revise_toc(project_id: str, req: AIRevisionRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        set_project_job(project_id, "revising_toc", "Przekazywanie uwag do architekta fabuły...", progress=10.0)
        launch_project_task(project_id, revise_toc_and_bible_task(project_id, req.instructions, req.chapter_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


@app.post("/api/projects/{project_id}/approve-toc")
def api_approve_toc(project_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    if not proj["chapters"]:
        raise HTTPException(status_code=400, detail="Spis treści musi zawierać przynajmniej jeden rozdział.")
    with get_conn() as conn:
        next_stage = "toc_approved" if proj["stage"] in ("config", "toc_draft") else proj["stage"]
        conn.execute("UPDATE projects SET stage = ?, updated_at = ? WHERE id = ?", (next_stage, utc_now_iso(), project_id))
    return get_project_full(project_id)


# --- Etap 2: Szczegółowy Konspekt Scen ---

@app.post("/api/projects/{project_id}/generate-outline")
async def api_generate_outline(project_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        set_project_job(project_id, "generating_outline", "Inicjowanie generowania szczegółowego konspektu scen...", progress=3.0)
        launch_project_task(project_id, generate_detailed_outline_task(project_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


@app.put("/api/projects/{project_id}/chapters/{chapter_id}/scenes")
def api_save_chapter_scenes(project_id: str, chapter_id: str, req: SaveChapterScenesRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    ch = next((c for c in proj["chapters"] if c["id"] == chapter_id), None)
    if not ch:
        raise HTTPException(status_code=404, detail="Nie znaleziono rozdziału.")

    existing_ids = {s["id"] for s in ch.get("scenes", [])}
    incoming_ids = {s.id for s in req.scenes if s.id and s.id in existing_ids}

    with get_conn() as conn:
        for old_id in existing_ids - incoming_ids:
            conn.execute("DELETE FROM scenes WHERE id = ? AND chapter_id = ?", (old_id, chapter_id))

        for idx, sc in enumerate(req.scenes, start=1):
            if sc.id and sc.id in existing_ids:
                conn.execute(
                    """
                    UPDATE scenes
                    SET scene_number = ?, title = ?, pov_character = ?, setting_and_time = ?,
                        characters_present = ?, synopsis = ?, conflict_and_stakes = ?,
                        emotional_beat_and_hook = ?, target_pages = ?
                    WHERE id = ? AND chapter_id = ?
                    """,
                    (
                        idx,
                        sc.title.strip(),
                        sc.pov_character.strip(),
                        sc.setting_and_time.strip(),
                        sc.characters_present.strip(),
                        sc.synopsis.strip(),
                        sc.conflict_and_stakes.strip(),
                        sc.emotional_beat_and_hook.strip(),
                        sc.target_pages,
                        sc.id,
                        chapter_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO scenes (
                        id, project_id, chapter_id, scene_number, title, pov_character,
                        setting_and_time, characters_present, synopsis, conflict_and_stakes,
                        emotional_beat_and_hook, target_pages, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                    """,
                    (
                        str(uuid.uuid4()),
                        project_id,
                        chapter_id,
                        idx,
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
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (utc_now_iso(), project_id))

    return get_project_full(project_id)


@app.post("/api/projects/{project_id}/revise-outline")
async def api_revise_outline(project_id: str, req: AIRevisionRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        set_project_job(project_id, "revising_outline", "Przekazywanie uwag do konspektu scen...", progress=8.0)
        launch_project_task(project_id, revise_outline_task(project_id, req.instructions, req.chapter_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


@app.post("/api/projects/{project_id}/approve-outline")
def api_approve_outline(project_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    if proj["stats"]["scene_count"] == 0:
        raise HTTPException(status_code=400, detail="Konspekt nie zawiera jeszcze żadnych scen.")
    with get_conn() as conn:
        next_stage = "outline_approved" if proj["stage"] in ("config", "toc_draft", "toc_approved", "outline_draft") else proj["stage"]
        conn.execute("UPDATE projects SET stage = ?, updated_at = ? WHERE id = ?", (next_stage, utc_now_iso(), project_id))
    return get_project_full(project_id)


# --- Etap 3: Pisanie treści, Autopilot, Edycja i Szlif Redaktorski ---

@app.post("/api/projects/{project_id}/autopilot/start")
async def api_start_autopilot(project_id: str, chapter_id: Optional[str] = Query(default=None)):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        set_project_job(project_id, "writing_autopilot", "Uruchamianie silnika pisarskiego Autopilot...")
        launch_project_task(project_id, autopilot_writer_task(project_id, chapter_id=chapter_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


@app.post("/api/projects/{project_id}/autopilot/pause")
def api_pause_autopilot(project_id: str):
    request_pause(project_id)
    set_project_job(project_id, "paused", "Zlecono wstrzymanie — Autopilot zatrzyma się po dokończeniu bieżącej sceny...")
    return {"pausing": True}


@app.put("/api/projects/{project_id}/scenes/{scene_id}/content")
def api_update_scene_content(project_id: str, scene_id: str, req: UpdateSceneContentRequest):
    text = req.content.strip()
    c_len = len(text)
    w_len = count_words(text)
    status = "completed" if text else "pending"
    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE scenes
            SET content = ?, char_count = ?, word_count = ?, status = ?
            WHERE id = ? AND project_id = ?
            """,
            (text, c_len, w_len, status, scene_id, project_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Nie znaleziono sceny.")
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (utc_now_iso(), project_id))
    return get_project_full(project_id)


@app.post("/api/projects/{project_id}/scenes/{scene_id}/write")
async def api_write_single_scene(project_id: str, scene_id: str, req: Optional[AIRevisionRequest] = Body(default=None)):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    instructions = req.instructions if req else ""
    try:
        set_project_job(project_id, "writing_autopilot", "Pisanie wybranej sceny...")
        launch_project_task(project_id, write_or_rewrite_scene_task(project_id, scene_id, instructions=instructions))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


@app.post("/api/projects/{project_id}/chapters/{chapter_id}/polish")
async def api_polish_chapter(project_id: str, chapter_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        set_project_job(project_id, "polishing_chapter", "Uruchamianie szlifu redaktorskiego rozdziału...", progress=5.0)
        launch_project_task(project_id, polish_chapter_task(project_id, chapter_id))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return {"started": True}


# --- Kreator Okładki i Strony Tytułowej ---

@app.put("/api/projects/{project_id}/cover")
def api_save_cover(project_id: str, req: SaveCoverRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    return save_cover_design_and_png(project_id, req.cover_design, req.rendered_png_data_url)


@app.post("/api/projects/{project_id}/cover/generate-copy")
async def api_generate_cover_copy(project_id: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        res = await generate_cover_copy(project_id)
        return res.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/projects/{project_id}/cover/generate-art")
async def api_generate_cover_art(project_id: str, req: GenerateCoverArtRequest):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    try:
        return await generate_cover_artwork(
            project_id=project_id,
            custom_art_prompt=req.art_prompt,
            prefer_raster=req.prefer_raster_image_model,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/projects/{project_id}/cover.png")
def api_get_cover_png(project_id: str, download: bool = Query(default=False)):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")
    cover_path = get_cover_png_path(project_id)
    if not cover_path.exists():
        raise HTTPException(status_code=404, detail="Okładka nie została jeszcze zapisana.")
    headers = {}
    if download:
        fn = quote(get_export_filename(proj, "okladka.png"))
        headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{fn}"
    return FileResponse(str(cover_path), media_type="image/png", headers=headers)


# --- Eksport plików ---

@app.get("/api/projects/{project_id}/export/{fmt}")
def api_export_project(project_id: str, fmt: str):
    proj = get_project_full(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Nie znaleziono projektu.")

    fmt = fmt.lower()
    if fmt == "docx":
        data = export_docx(proj)
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        filename = get_export_filename(proj, "docx")
    elif fmt == "epub":
        data = export_epub(proj)
        mime = "application/epub+zip"
        filename = get_export_filename(proj, "epub")
    elif fmt == "pdf":
        data = export_pdf(proj)
        mime = "application/pdf"
        filename = get_export_filename(proj, "pdf")
    elif fmt == "md":
        data = export_markdown(proj, include_outline=False)
        mime = "text/markdown; charset=utf-8"
        filename = get_export_filename(proj, "md")
    elif fmt == "md_outline":
        data = export_markdown(proj, include_outline=True)
        mime = "text/markdown; charset=utf-8"
        filename = get_export_filename(proj, "konspekt_i_tekst.md")
    elif fmt == "txt":
        data = export_txt(proj)
        mime = "text/plain; charset=utf-8"
        filename = get_export_filename(proj, "txt")
    elif fmt == "json":
        data = export_project_backup_json(proj)
        mime = "application/json; charset=utf-8"
        filename = get_export_filename(proj, "backup.json")
    else:
        raise HTTPException(status_code=400, detail=f"Nieobsługiwany format eksportu: {fmt}")

    encoded_fn = quote(filename)
    return Response(
        content=data,
        media_type=mime,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_fn}",
        },
    )


# Serwowanie zbudowanego frontendu (opcjonalny tryb produkcyjny jednego serwera)
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8666, reload=False)
