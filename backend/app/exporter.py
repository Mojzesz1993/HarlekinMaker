"""Moduł eksportu powieści do formatów DOCX (maszynopis), EPUB, PDF (Unicode), Markdown, TXT i JSON."""

import io
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from ebooklib import epub
from fpdf import FPDF


def _slugify_filename(title: str) -> str:
    clean = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    clean = re.sub(r"[-\s]+", "_", clean)
    return clean[:60] or "powiesc"


def _split_paragraphs(content: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\n", content) if p.strip()]


def export_markdown(project: Dict[str, Any], include_outline: bool = False) -> bytes:
    lines: List[str] = []
    lines.append(f"# {project['title']}")
    if project.get("subtitle"):
        lines.append(f"### *{project['subtitle']}*")
    lines.append("")
    if project.get("logline"):
        lines.append(f"> {project['logline']}")
        lines.append("")

    stats = project.get("stats", {})
    lines.append(
        f"**Język:** {project['target_language']} | "
        f"**Objętość:** {stats.get('written_pages', 0)} / {project['target_pages']} stron maszynopisu "
        f"({stats.get('total_words', 0)} słów)"
    )
    lines.append("\n---\n")

    if include_outline and project.get("story_bible"):
        bible = project["story_bible"]
        lines.append("## Biblia Powieści\n")
        if bible.get("main_conflict_and_arc"):
            lines.append(f"**Główna oś fabularna:** {bible['main_conflict_and_arc']}\n")
        for ch_card in bible.get("characters", []):
            lines.append(f"- **{ch_card.get('name')}** ({ch_card.get('role')}, {ch_card.get('age')}): {ch_card.get('personality')}")
        lines.append("\n---\n")

    for ch in project.get("chapters", []):
        lines.append(f"## Rozdział {ch['chapter_number']}: {ch['title']}\n" if project["target_language"].lower().startswith("pol") else f"## {ch['chapter_number']}. {ch['title']}\n")
        if include_outline and ch.get("summary"):
            lines.append(f"*Zarys rozdziału: {ch['summary']}*\n")
        written_scenes = [s for s in ch.get("scenes", []) if s.get("content", "").strip()]
        for idx, sc in enumerate(written_scenes):
            if idx > 0:
                lines.append("\n* * *\n")
            lines.append(sc["content"].strip())
            lines.append("")
        if not written_scenes and include_outline:
            for sc in ch.get("scenes", []):
                lines.append(f"### Scena {sc['scene_number']}: {sc['title']} (POV: {sc['pov_character']})")
                lines.append(sc.get("synopsis", ""))
                lines.append("")
        lines.append("\n")

    return "\n".join(lines).encode("utf-8")


def export_txt(project: Dict[str, Any]) -> bytes:
    lines: List[str] = [project["title"].upper()]
    if project.get("subtitle"):
        lines.append(project["subtitle"])
    lines.append("=" * 60)
    lines.append("")

    for ch in project.get("chapters", []):
        header = f"{ch['chapter_number']}. {ch['title']}"
        lines.append(header)
        lines.append("-" * len(header))
        lines.append("")
        written_scenes = [s for s in ch.get("scenes", []) if s.get("content", "").strip()]
        for idx, sc in enumerate(written_scenes):
            if idx > 0:
                lines.append("")
                lines.append("          * * *")
                lines.append("")
            for p in _split_paragraphs(sc["content"]):
                lines.append("    " + p)
            lines.append("")
        lines.append("\n")

    return "\r\n".join(lines).encode("utf-8")


def export_docx(project: Dict[str, Any]) -> bytes:
    """Generuje sformatowany maszynopis wydawniczy DOCX."""
    doc = Document()

    # Marginesy wydawnicze 2.5 cm
    for section in doc.sections:
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Georgia"
    normal_style.font.size = Pt(12)
    normal_style.paragraph_format.line_spacing = 1.5
    normal_style.paragraph_format.space_after = Pt(0)

    # Strona tytułowa
    for _ in range(5):
        doc.add_paragraph("")

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_p.add_run(project["title"])
    title_run.bold = True
    title_run.font.size = Pt(26)
    title_run.font.name = "Georgia"

    if project.get("subtitle"):
        sub_p = doc.add_paragraph()
        sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_run = sub_p.add_run(project["subtitle"])
        sub_run.italic = True
        sub_run.font.size = Pt(15)
        sub_run.font.name = "Georgia"

    if project.get("logline"):
        doc.add_paragraph("")
        log_p = doc.add_paragraph()
        log_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        log_run = log_p.add_run(project["logline"])
        log_run.font.size = Pt(11)

    stats = project.get("stats", {})
    doc.add_paragraph("")
    meta_p = doc.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta_p.add_run(
        f"Stron maszynopisu (1800 zn.): {stats.get('written_pages', 0)} | Słów: {stats.get('total_words', 0)}"
    )
    meta_run.font.size = Pt(10)

    doc.add_page_break()

    # Spis treści
    toc_heading = doc.add_paragraph()
    toc_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_run = toc_heading.add_run("SPIS TREŚCI" if project["target_language"].lower().startswith("pol") else "CONTENTS")
    toc_run.bold = True
    toc_run.font.size = Pt(16)
    doc.add_paragraph("")

    for ch in project.get("chapters", []):
        tp = doc.add_paragraph()
        tp.paragraph_format.first_line_indent = Cm(0)
        tp.paragraph_format.space_after = Pt(4)
        tp.add_run(f"{ch['chapter_number']}. {ch['title']}")

    # Rozdziały właściwe
    for ch in project.get("chapters", []):
        doc.add_page_break()
        ch_num_p = doc.add_paragraph()
        ch_num_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ch_num_p.paragraph_format.space_before = Pt(24)
        ch_num_p.paragraph_format.space_after = Pt(6)
        r_num = ch_num_p.add_run(str(ch["chapter_number"]))
        r_num.bold = True
        r_num.font.size = Pt(14)

        ch_title_p = doc.add_paragraph()
        ch_title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ch_title_p.paragraph_format.space_after = Pt(24)
        r_title = ch_title_p.add_run(ch["title"])
        r_title.bold = True
        r_title.font.size = Pt(18)

        written_scenes = [s for s in ch.get("scenes", []) if s.get("content", "").strip()]
        for s_idx, sc in enumerate(written_scenes):
            if s_idx > 0:
                sep = doc.add_paragraph()
                sep.alignment = WD_ALIGN_PARAGRAPH.CENTER
                sep.paragraph_format.space_before = Pt(12)
                sep.paragraph_format.space_after = Pt(12)
                sep.paragraph_format.first_line_indent = Cm(0)
                sep.add_run("*  *  *")

            paragraphs = _split_paragraphs(sc["content"])
            for p_idx, para_text in enumerate(paragraphs):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.paragraph_format.first_line_indent = Cm(0) if p_idx == 0 else Cm(0.75)
                p.paragraph_format.line_spacing = 1.5
                p.add_run(para_text)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_epub(project: Dict[str, Any]) -> bytes:
    """Generuje kompletny plik e-booka EPUB z arkuszem stylów i nawigacją."""
    book = epub.EpubBook()
    book.set_identifier(f"harlekinmaker-{project['id']}")
    book.set_title(project["title"])
    lang_code = "pl"
    tl = project["target_language"].lower()
    for code, prefix in [("en", "ang"), ("en", "eng"), ("de", "nie"), ("es", "his"), ("fr", "fra"), ("it", "wło"), ("uk", "ukr")]:
        if prefix in tl:
            lang_code = code
            break
    book.set_language(lang_code)
    book.add_author("HarlekinMaker AI Studio")

    style_css = """
    body { font-family: Georgia, serif; line-height: 1.6; margin: 5%; }
    h1 { text-align: center; margin-top: 2em; margin-bottom: 0.3em; font-size: 1.6em; }
    h2 { text-align: center; font-weight: normal; font-style: italic; margin-bottom: 2em; font-size: 1.2em; }
    p { text-align: justify; text-indent: 1.5em; margin: 0; }
    p.first { text-indent: 0; }
    .scene-break { text-align: center; text-indent: 0; margin: 1.5em 0; letter-spacing: 0.4em; }
    """
    nav_css = epub.EpubItem(uid="style_nav", file_name="style/nav.css", media_type="text/css", content=style_css.encode("utf-8"))
    book.add_item(nav_css)

    intro_html = f"<h1>{project['title']}</h1>"
    if project.get("subtitle"):
        intro_html += f"<h2>{project['subtitle']}</h2>"
    if project.get("logline"):
        intro_html += f"<p class='first'>{project['logline']}</p>"
    intro_item = epub.EpubHtml(title=project["title"], file_name="intro.xhtml", lang=lang_code)
    intro_item.content = intro_html.encode("utf-8")
    intro_item.add_item(nav_css)
    book.add_item(intro_item)

    epub_chapters = []
    for ch in project.get("chapters", []):
        ch_title_full = f"{ch['chapter_number']}. {ch['title']}"
        c_item = epub.EpubHtml(title=ch_title_full, file_name=f"chap_{ch['chapter_number']:03d}.xhtml", lang=lang_code)
        body_parts = [f"<h1>{ch['chapter_number']}</h1>", f"<h2>{ch['title']}</h2>"]
        written_scenes = [s for s in ch.get("scenes", []) if s.get("content", "").strip()]
        for s_idx, sc in enumerate(written_scenes):
            if s_idx > 0:
                body_parts.append("<p class='scene-break'>* * *</p>")
            for p_idx, para in enumerate(_split_paragraphs(sc["content"])):
                esc = para.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                cls = " class='first'" if p_idx == 0 else ""
                body_parts.append(f"<p{cls}>{esc}</p>")
        c_item.content = "\n".join(body_parts).encode("utf-8")
        c_item.add_item(nav_css)
        book.add_item(c_item)
        epub_chapters.append(c_item)

    book.toc = tuple(epub_chapters)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", intro_item] + epub_chapters

    buf = io.BytesIO()
    epub.write_epub(buf, book, {})
    return buf.getvalue()


def _find_windows_unicode_fonts() -> Optional[Dict[str, str]]:
    fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = [
        ("Georgia", "georgia.ttf", "georgiab.ttf", "georgiai.ttf"),
        ("Times", "times.ttf", "timesbd.ttf", "timesi.ttf"),
        ("SegoeUI", "segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf"),
        ("Arial", "arial.ttf", "arialbd.ttf", "ariali.ttf"),
    ]
    for fam, reg, bold, ital in candidates:
        reg_p = fonts_dir / reg
        if reg_p.exists():
            return {
                "family": fam,
                "regular": str(reg_p),
                "bold": str(fonts_dir / bold) if (fonts_dir / bold).exists() else str(reg_p),
                "italic": str(fonts_dir / ital) if (fonts_dir / ital).exists() else str(reg_p),
            }
    return None


class _NovelPDF(FPDF):
    def __init__(self, book_title: str, font_family_name: str):
        super().__init__(format="A5")
        self.book_title = book_title
        self.font_family_name = font_family_name

    def footer(self):
        if self.page_no() > 1:
            self.set_y(-12)
            self.set_font(self.font_family_name, "", 9)
            self.set_text_color(120, 120, 120)
            self.cell(0, 8, str(self.page_no()), align="C")


def export_pdf(project: Dict[str, Any]) -> bytes:
    """Generuje książkowy PDF (format A5) z pełną obsługą znaków Unicode."""
    font_info = _find_windows_unicode_fonts()
    fam = font_info["family"] if font_info else "Helvetica"

    pdf = _NovelPDF(project["title"], fam)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)

    if font_info:
        pdf.add_font(fam, "", font_info["regular"])
        pdf.add_font(fam, "B", font_info["bold"])
        pdf.add_font(fam, "I", font_info["italic"])

    # Strona tytułowa
    pdf.add_page()
    pdf.ln(45)
    pdf.set_font(fam, "B", 20)
    pdf.multi_cell(0, 10, project["title"], align="C")
    if project.get("subtitle"):
        pdf.ln(4)
        pdf.set_font(fam, "I", 12)
        pdf.multi_cell(0, 7, project["subtitle"], align="C")
    if project.get("logline"):
        pdf.ln(10)
        pdf.set_font(fam, "", 10)
        pdf.multi_cell(0, 6, project["logline"], align="C")

    for ch in project.get("chapters", []):
        pdf.add_page()
        pdf.ln(12)
        pdf.set_font(fam, "B", 12)
        pdf.cell(0, 8, str(ch["chapter_number"]), new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.set_font(fam, "B", 15)
        pdf.multi_cell(0, 8, ch["title"], align="C")
        pdf.ln(8)

        written_scenes = [s for s in ch.get("scenes", []) if s.get("content", "").strip()]
        for s_idx, sc in enumerate(written_scenes):
            if s_idx > 0:
                pdf.ln(4)
                pdf.set_font(fam, "", 11)
                pdf.cell(0, 6, "*   *   *", new_x="LMARGIN", new_y="NEXT", align="C")
                pdf.ln(4)

            pdf.set_font(fam, "", 10.5)
            for p_idx, para in enumerate(_split_paragraphs(sc["content"])):
                indent = "" if p_idx == 0 else "    "
                pdf.multi_cell(0, 5.8, indent + para)
                pdf.ln(1.2)

    return bytes(pdf.output())


def export_project_backup_json(project: Dict[str, Any]) -> bytes:
    return json.dumps(project, ensure_ascii=False, indent=2).encode("utf-8")


def get_export_filename(project: Dict[str, Any], ext: str) -> str:
    return f"{_slugify_filename(project['title'])}.{ext}"
