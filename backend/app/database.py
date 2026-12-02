"""Warstwa persystencji SQLite dla projektów powieści, rozdziałów, scen i ustawień."""

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
COVERS_DIR = DATA_DIR / "covers"
COVERS_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "harlekin_maker.db"

# Załaduj ewentualny plik .env z katalogu głównego lub backend/
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")

DEFAULT_SETTINGS = {
    "api_key": "",
    "planning_model": "gemini-3.5-flash-lite",
    "prose_model": "gemini-3.5-flash-lite",
    "memory_model": "gemini-3.5-flash-lite",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn():
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT '',
                subtitle TEXT NOT NULL DEFAULT '',
                logline TEXT NOT NULL DEFAULT '',
                topic TEXT NOT NULL,
                target_language TEXT NOT NULL DEFAULT 'Polski',
                outline_in_polish INTEGER NOT NULL DEFAULT 0,
                target_pages INTEGER NOT NULL DEFAULT 320,
                stage TEXT NOT NULL DEFAULT 'config',
                parameters_json TEXT NOT NULL DEFAULT '{}',
                story_bible_json TEXT NOT NULL DEFAULT '{}',
                rolling_memory_json TEXT NOT NULL DEFAULT '{}',
                job_status TEXT NOT NULL DEFAULT 'idle',
                job_message TEXT NOT NULL DEFAULT '',
                job_progress REAL NOT NULL DEFAULT 0,
                job_error TEXT NOT NULL DEFAULT '',
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chapters (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                chapter_number INTEGER NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL DEFAULT '',
                turning_point TEXT NOT NULL DEFAULT '',
                target_pages REAL NOT NULL DEFAULT 12.0,
                chapter_memory_summary TEXT NOT NULL DEFAULT '',
                is_polished INTEGER NOT NULL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_chapters_project ON chapters(project_id, chapter_number);

            CREATE TABLE IF NOT EXISTS scenes (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                chapter_id TEXT NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
                scene_number INTEGER NOT NULL,
                title TEXT NOT NULL,
                pov_character TEXT NOT NULL DEFAULT '',
                setting_and_time TEXT NOT NULL DEFAULT '',
                characters_present TEXT NOT NULL DEFAULT '',
                synopsis TEXT NOT NULL DEFAULT '',
                conflict_and_stakes TEXT NOT NULL DEFAULT '',
                emotional_beat_and_hook TEXT NOT NULL DEFAULT '',
                target_pages REAL NOT NULL DEFAULT 3.5,
                content TEXT NOT NULL DEFAULT '',
                char_count INTEGER NOT NULL DEFAULT 0,
                word_count INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'pending'
            );

            CREATE INDEX IF NOT EXISTS idx_scenes_chapter ON scenes(chapter_id, scene_number);
            CREATE INDEX IF NOT EXISTS idx_scenes_project ON scenes(project_id);
            """
        )
        # Na starcie serwera zresetuj zawieszone zadania w tle do 'paused' / 'idle'
        conn.execute(
            """
            UPDATE projects
            SET job_status = CASE
                WHEN job_status = 'writing_autopilot' THEN 'paused'
                WHEN job_status IN ('generating_toc', 'revising_toc', 'generating_outline', 'revising_outline', 'polishing_chapter') THEN 'idle'
                ELSE job_status
            END,
            job_message = CASE
                WHEN job_status = 'writing_autopilot' THEN 'Wstrzymano po restarcie serwera — kliknij Wznów Autopilot.'
                ELSE ''
            END
            WHERE job_status NOT IN ('idle', 'paused', 'error');
            """
        )
        conn.execute("UPDATE scenes SET status = 'pending' WHERE status = 'generating';")
        # Automatyczna migracja wycofanych modeli gemini-2.5-* na aktualne modele Gemini 3.x
        conn.execute(
            "UPDATE settings SET value = 'gemini-3.8-flash' WHERE key IN ('planning_model', 'prose_model') AND value LIKE 'gemini-2.5%';"
        )
        conn.execute(
            "UPDATE settings SET value = 'gemini-3.5-flash-lite' WHERE key = 'memory_model' AND value LIKE 'gemini-2.5%';"
        )
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(projects)").fetchall()}
        if "cover_design_json" not in cols:
            conn.execute("ALTER TABLE projects ADD COLUMN cover_design_json TEXT NOT NULL DEFAULT '{}';")


def get_settings() -> Dict[str, Any]:
    result = dict(DEFAULT_SETTINGS)
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        for r in rows:
            result[r["key"]] = r["value"]
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    effective_key = result.get("api_key", "").strip() or env_key
    return {
        "planning_model": result["planning_model"],
        "prose_model": result["prose_model"],
        "memory_model": result["memory_model"],
        "has_api_key": bool(effective_key),
        "api_key_source": "ui" if result.get("api_key", "").strip() else ("env" if env_key else "none"),
        "masked_api_key": (effective_key[:6] + "..." + effective_key[-4:]) if len(effective_key) > 10 else "",
    }


def get_raw_api_key() -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = 'api_key'").fetchone()
        if row and row["value"].strip():
            return row["value"].strip()
    return os.getenv("GEMINI_API_KEY", "").strip()


def update_settings(updates: Dict[str, Optional[str]]) -> Dict[str, Any]:
    with get_conn() as conn:
        for k, v in updates.items():
            if v is not None and k in DEFAULT_SETTINGS:
                conn.execute(
                    "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, v.strip()),
                )
    return get_settings()


def add_project_tokens(project_id: str, prompt_tokens: int, completion_tokens: int) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE projects
            SET prompt_tokens = prompt_tokens + ?,
                completion_tokens = completion_tokens + ?,
                updated_at = ?
            WHERE id = ?
            """,
            (max(0, prompt_tokens), max(0, completion_tokens), utc_now_iso(), project_id),
        )


def set_project_job(
    project_id: str,
    status: str,
    message: str = "",
    progress: Optional[float] = None,
    error: str = "",
) -> None:
    with get_conn() as conn:
        if progress is not None:
            conn.execute(
                """
                UPDATE projects
                SET job_status = ?, job_message = ?, job_progress = ?, job_error = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, message, progress, error, utc_now_iso(), project_id),
            )
        else:
            conn.execute(
                """
                UPDATE projects
                SET job_status = ?, job_message = ?, job_error = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, message, error, utc_now_iso(), project_id),
            )


def create_project(
    title: str,
    topic: str,
    target_language: str,
    outline_in_polish: bool,
    target_pages: int,
    parameters: Dict[str, Any],
) -> str:
    project_id = str(uuid.uuid4())
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, title, topic, target_language, outline_in_polish, target_pages,
                stage, parameters_json, story_bible_json, rolling_memory_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'config', ?, '{}', '{}', ?, ?)
            """,
            (
                project_id,
                title.strip() or "Nowa powieść (bez tytułu)",
                topic.strip(),
                target_language,
                1 if outline_in_polish else 0,
                target_pages,
                json.dumps(parameters, ensure_ascii=False),
                now,
                now,
            ),
        )
    return project_id


def list_projects() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT p.*,
                (SELECT COUNT(*) FROM chapters c WHERE c.project_id = p.id) AS chapter_count,
                (SELECT COUNT(*) FROM scenes s WHERE s.project_id = p.id) AS scene_count,
                (SELECT COUNT(*) FROM scenes s WHERE s.project_id = p.id AND s.status = 'completed') AS completed_scene_count,
                (SELECT COALESCE(SUM(s.char_count), 0) FROM scenes s WHERE s.project_id = p.id) AS total_chars,
                (SELECT COALESCE(SUM(s.word_count), 0) FROM scenes s WHERE s.project_id = p.id) AS total_words
            FROM projects p
            ORDER BY p.updated_at DESC
            """
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["outline_in_polish"] = bool(d["outline_in_polish"])
            d["parameters"] = json.loads(d.pop("parameters_json") or "{}")
            d.pop("story_bible_json", None)
            d.pop("rolling_memory_json", None)
            d.pop("cover_design_json", None)
            d["has_cover_image"] = get_cover_png_path(d["id"]).exists()
            d["written_pages"] = round(d["total_chars"] / 1800.0, 1)
            result.append(d)
        return result


def get_cover_png_path(project_id: str) -> Path:
    return COVERS_DIR / f"{project_id}.png"


def get_project_full(project_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            return None
        p = dict(row)
        p["outline_in_polish"] = bool(p["outline_in_polish"])
        p["parameters"] = json.loads(p.pop("parameters_json") or "{}")
        p["story_bible"] = json.loads(p.pop("story_bible_json") or "{}")
        p["rolling_memory"] = json.loads(p.pop("rolling_memory_json") or "{}")
        p["cover_design"] = json.loads(p.pop("cover_design_json", "{}") or "{}")
        p["has_cover_image"] = get_cover_png_path(project_id).exists()

        ch_rows = conn.execute(
            "SELECT * FROM chapters WHERE project_id = ? ORDER BY chapter_number ASC",
            (project_id,),
        ).fetchall()
        sc_rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_number ASC",
            (project_id,),
        ).fetchall()

        scenes_by_chapter: Dict[str, List[Dict[str, Any]]] = {}
        total_chars = 0
        total_words = 0
        completed_scenes = 0
        for s in sc_rows:
            sd = dict(s)
            sd["written_pages"] = round(sd["char_count"] / 1800.0, 2)
            total_chars += sd["char_count"]
            total_words += sd["word_count"]
            if sd["status"] == "completed":
                completed_scenes += 1
            scenes_by_chapter.setdefault(sd["chapter_id"], []).append(sd)

        chapters = []
        for c in ch_rows:
            cd = dict(c)
            cd["is_polished"] = bool(cd["is_polished"])
            ch_scenes = scenes_by_chapter.get(cd["id"], [])
            ch_chars = sum(x["char_count"] for x in ch_scenes)
            ch_words = sum(x["word_count"] for x in ch_scenes)
            cd["scenes"] = ch_scenes
            cd["char_count"] = ch_chars
            cd["word_count"] = ch_words
            cd["written_pages"] = round(ch_chars / 1800.0, 1)
            chapters.append(cd)

        p["chapters"] = chapters
        p["stats"] = {
            "chapter_count": len(chapters),
            "scene_count": len(sc_rows),
            "completed_scene_count": completed_scenes,
            "total_chars": total_chars,
            "total_words": total_words,
            "written_pages": round(total_chars / 1800.0, 1),
            "planned_chapter_pages": round(sum(c["target_pages"] for c in chapters), 1),
            "planned_scene_pages": round(sum(s["target_pages"] for s in sc_rows), 1),
        }
        return p


def delete_project(project_id: str) -> bool:
    cover_file = get_cover_png_path(project_id)
    if cover_file.exists():
        try:
            cover_file.unlink()
        except OSError:
            pass
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return cur.rowcount > 0


def count_words(text: str) -> int:
    return len(text.split()) if text.strip() else 0
