"""Moduł eksportu powieści do formatów DOCX (maszynopis z okładką i kartą tytułową), EPUB, PDF (Unicode), Markdown, TXT i JSON."""

import html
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

from .database import get_cover_png_path


def _slugify_filename(title: str) -> str:
    clean = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    clean = re.sub(r"[-\s]+", "_", clean)
    return clean[:60] or "powiesc"


def _split_paragraphs(content: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\n", content) if p.strip()]


def _get_cover_meta(project: Dict[str, Any]) -> Dict[str, str]:
    cd = project.get("cover_design") or {}
    return {
        "author_name": (cd.get("author_name") or "").strip(),
        "series_name": (cd.get("series_name") or "").strip(),
        "tagline": (cd.get("tagline") or "").strip(),
        "publisher": (cd.get("publisher") or "").strip(),
        "publication_place_and_year": (cd.get("publication_place_and_year") or "").strip(),
        "dedication": (cd.get("dedication") or "").strip(),
        "epigraph_text": (cd.get("epigraph_text") or "").strip(),
        "epigraph_author": (cd.get("epigraph_author") or "").strip(),
        "blurb": (cd.get("blurb") or "").strip(),
    }


def export_markdown(project: Dict[str, Any], include_outline: bool = False) -> bytes:
    meta = _get_cover_meta(project)
    lines: List[str] = []
    if meta["series_name"]:
        lines.append(f"*{meta['series_name']}*\n")
    if meta["author_name"]:
        lines.append(f"**{meta['author_name']}**\n")
    lines.append(f"# {project['title']}")
    if project.get("subtitle"):
        lines.append(f"### *{project['subtitle']}*")
    lines.append("")
    if meta["tagline"]:
        lines.append(f"*{meta['tagline']}*\n")
    if meta["publisher"] or meta["publication_place_and_year"]:
        pub_line = " • ".join(x for x in [meta["publisher"], meta["publication_place_and_year"]] if x)
        lines.append(f"{pub_line}\n")

    if meta["dedication"]:
        lines.append(f"\n> *{meta['dedication']}*\n")
    if meta["epigraph_text"]:
        ep_auth = f" — {meta['epigraph_author']}" if meta["epigraph_author"] else ""
        lines.append(f"\n> „{meta['epigraph_text']}”{ep_auth}\n")

    if meta["blurb"]:
        lines.append("### Opis wydawniczy\n")
        lines.append(meta["blurb"] + "\n")
    elif project.get("logline"):
        lines.append(f"> {project['logline']}\n")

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
            lines.append(
                f"- **{ch_card.get('name')}** ({ch_card.get('role')}, {ch_card.get('age')}): {ch_card.get('personality')}"
            )
        lines.append("\n---\n")

    for ch in project.get("chapters", []):
        lines.append(
            f"## Rozdział {ch['chapter_number']}: {ch['title']}\n"
            if project["target_language"].lower().startswith("pol")
            else f"## {ch['chapter_number']}. {ch['title']}\n"
        )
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
    meta = _get_cover_meta(project)
    lines: List[str] = []
    if meta["author_name"]:
        lines.append(meta["author_name"])
    lines.append(project["title"].upper())
    if project.get("subtitle"):
        lines.append(project["subtitle"])
    if meta["publisher"] or meta["publication_place_and_year"]:
        lines.append(" | ".join(x for x in [meta["publisher"], meta["publication_place_and_year"]] if x))
    lines.append("=" * 60)
    lines.append("")

    if meta["dedication"]:
        lines.append(meta["dedication"])
        lines.append("")
    if meta["epigraph_text"]:
        lines.append(f'"{meta["epigraph_text"]}"')
        if meta["epigraph_author"]:
            lines.append(f"  — {meta['epigraph_author']}")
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
    """Generuje sformatowany maszynopis wydawniczy DOCX wraz z okładką, stroną tytułową, dedykacją i mottem."""
    doc = Document()
    meta = _get_cover_meta(project)
    cover_path = get_cover_png_path(project["id"])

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

    # 1. Okładka graficzna (jeśli zapisano)
    if cover_path.exists():
        cov_p = doc.add_paragraph()
        cov_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cov_p.paragraph_format.first_line_indent = Cm(0)
        cov_run = cov_p.add_run()
        cov_run.add_picture(str(cover_path), width=Cm(14.0))
        doc.add_page_break()

    # 2. Strona tytułowa wydawnicza
    if meta["series_name"]:
        ser_p = doc.add_paragraph()
        ser_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ser_p.paragraph_format.first_line_indent = Cm(0)
        ser_r = ser_p.add_run(meta["series_name"].upper())
        ser_r.font.size = Pt(10)
        ser_r.italic = True

    for _ in range(3):
        doc.add_paragraph("")

    if meta["author_name"]:
        auth_p = doc.add_paragraph()
        auth_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        auth_p.paragraph_format.first_line_indent = Cm(0)
        auth_p.paragraph_format.space_after = Pt(12)
        auth_r = auth_p.add_run(meta["author_name"])
        auth_r.font.size = Pt(16)

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.first_line_indent = Cm(0)
    title_run = title_p.add_run(project["title"])
    title_run.bold = True
    title_run.font.size = Pt(26)
    title_run.font.name = "Georgia"

    if project.get("subtitle"):
        sub_p = doc.add_paragraph()
        sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_p.paragraph_format.first_line_indent = Cm(0)
        sub_run = sub_p.add_run(project["subtitle"])
        sub_run.italic = True
        sub_run.font.size = Pt(14)

    if meta["tagline"]:
        doc.add_paragraph("")
        tag_p = doc.add_paragraph()
        tag_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        tag_p.paragraph_format.first_line_indent = Cm(0)
        tag_r = tag_p.add_run(meta["tagline"])
        tag_r.italic = True
        tag_r.font.size = Pt(11)

    for _ in range(5):
        doc.add_paragraph("")

    if meta["publisher"] or meta["publication_place_and_year"]:
        pub_p = doc.add_paragraph()
        pub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pub_p.paragraph_format.first_line_indent = Cm(0)
        pub_r = pub_p.add_run(
            "\n".join(x for x in [meta["publisher"], meta["publication_place_and_year"]] if x)
        )
        pub_r.font.size = Pt(11)

    stats = project.get("stats", {})
    meta_p = doc.add_paragraph()
    meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_p.paragraph_format.first_line_indent = Cm(0)
    meta_p.paragraph_format.space_before = Pt(12)
    meta_run = meta_p.add_run(
        f"Stron maszynopisu (1800 zn.): {stats.get('written_pages', 0)} | Słów: {stats.get('total_words', 0)}"
    )
    meta_run.font.size = Pt(9.5)

    # 3. Karta dedykacji i motta (jeśli uzupełniono)
    if meta["dedication"] or meta["epigraph_text"]:
        doc.add_page_break()
        for _ in range(4):
            doc.add_paragraph("")
        if meta["dedication"]:
            ded_p = doc.add_paragraph()
            ded_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ded_p.paragraph_format.first_line_indent = Cm(0)
            ded_p.paragraph_format.space_after = Pt(36)
            ded_r = ded_p.add_run(meta["dedication"])
            ded_r.italic = True
            ded_r.font.size = Pt(12)

        if meta["epigraph_text"]:
            epi_p = doc.add_paragraph()
            epi_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            epi_p.paragraph_format.left_indent = Cm(4.0)
            epi_p.paragraph_format.first_line_indent = Cm(0)
            epi_r = epi_p.add_run(f"„{meta['epigraph_text']}”")
            epi_r.italic = True
            epi_r.font.size = Pt(11)
            if meta["epigraph_author"]:
                epa_p = doc.add_paragraph()
                epa_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                epa_p.paragraph_format.first_line_indent = Cm(0)
                epa_r = epa_p.add_run(f"— {meta['epigraph_author']}")
                epa_r.font.size = Pt(10)

    doc.add_page_break()

    # 4. Spis treści
    toc_heading = doc.add_paragraph()
    toc_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_heading.paragraph_format.first_line_indent = Cm(0)
    toc_run = toc_heading.add_run(
        "SPIS TREŚCI" if project["target_language"].lower().startswith("pol") else "CONTENTS"
    )
    toc_run.bold = True
    toc_run.font.size = Pt(16)
    doc.add_paragraph("")

    for ch in project.get("chapters", []):
        tp = doc.add_paragraph()
        tp.paragraph_format.first_line_indent = Cm(0)
        tp.paragraph_format.space_after = Pt(4)
        tp.add_run(f"{ch['chapter_number']}. {ch['title']}")

    # 5. Rozdziały właściwe
    for ch in project.get("chapters", []):
        doc.add_page_break()
        ch_num_p = doc.add_paragraph()
        ch_num_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ch_num_p.paragraph_format.first_line_indent = Cm(0)
        ch_num_p.paragraph_format.space_before = Pt(24)
        ch_num_p.paragraph_format.space_after = Pt(6)
        r_num = ch_num_p.add_run(str(ch["chapter_number"]))
        r_num.bold = True
        r_num.font.size = Pt(14)

        ch_title_p = doc.add_paragraph()
        ch_title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ch_title_p.paragraph_format.first_line_indent = Cm(0)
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

    if meta["blurb"]:
        doc.add_page_break()
        bh = doc.add_paragraph()
        bh.alignment = WD_ALIGN_PARAGRAPH.CENTER
        bh.paragraph_format.first_line_indent = Cm(0)
        bh.paragraph_format.space_after = Pt(16)
        bhr = bh.add_run(project["title"])
        bhr.bold = True
        bhr.font.size = Pt(15)
        for para in _split_paragraphs(meta["blurb"]):
            bp = doc.add_paragraph()
            bp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            bp.paragraph_format.first_line_indent = Cm(0)
            bp.paragraph_format.space_after = Pt(8)
            bp.add_run(para)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_epub(project: Dict[str, Any]) -> bytes:
    """Generuje czytnikowy e-book EPUB z osadzoną okładką, stroną tytułową, dedykacją i rozdziałami."""
    meta = _get_cover_meta(project)
    cover_path = get_cover_png_path(project["id"])

    book = epub.EpubBook()
    book.set_identifier(f"harlekinmaker-{project['id']}")
    book.set_title(project["title"])
    lang_code = "pl"
    tl = project["target_language"].lower()
    for code, prefix in [
        ("en", "ang"),
        ("en", "eng"),
        ("de", "nie"),
        ("es", "his"),
        ("fr", "fra"),
        ("it", "wło"),
        ("uk", "ukr"),
    ]:
        if prefix in tl:
            lang_code = code
            break
    book.set_language(lang_code)
    book.add_author(meta["author_name"] or "HarlekinMaker AI Studio")
    if meta["blurb"] or project.get("logline"):
        book.add_metadata("DC", "description", meta["blurb"] or project.get("logline", ""))

    if cover_path.exists():
        book.set_cover("cover.png", cover_path.read_bytes())

    style_css = """
    body { font-family: Georgia, serif; line-height: 1.6; margin: 5%; }
    h1 { text-align: center; margin-top: 1.8em; margin-bottom: 0.3em; font-size: 1.7em; }
    h2 { text-align: center; font-weight: normal; font-style: italic; margin-bottom: 2em; font-size: 1.2em; }
    p { text-align: justify; text-indent: 1.5em; margin: 0; }
    p.first { text-indent: 0; }
    .title-box { text-align: center; margin-top: 15%; }
    .series { font-size: 0.85em; letter-spacing: 0.18em; text-transform: uppercase; text-indent: 0; text-align: center; }
    .author { font-size: 1.2em; margin-top: 1.5em; text-indent: 0; text-align: center; }
    .publisher { font-size: 0.9em; margin-top: 4em; text-indent: 0; text-align: center; color: #555; }
    .dedication { text-align: center; font-style: italic; margin-top: 25%; text-indent: 0; }
    .epigraph { text-align: right; font-style: italic; margin-top: 3em; margin-left: 20%; text-indent: 0; }
    .scene-break { text-align: center; text-indent: 0; margin: 1.5em 0; letter-spacing: 0.4em; }
    """
    nav_css = epub.EpubItem(
        uid="style_nav",
        file_name="style/nav.css",
        media_type="text/css",
        content=style_css.encode("utf-8"),
    )
    book.add_item(nav_css)

    # Karta tytułowa XHTML
    tp_parts = ["<div class='title-box'>"]
    if meta["series_name"]:
        tp_parts.append(f"<p class='series'>{html.escape(meta['series_name'])}</p>")
    if meta["author_name"]:
        tp_parts.append(f"<p class='author'>{html.escape(meta['author_name'])}</p>")
    tp_parts.append(f"<h1>{html.escape(project['title'])}</h1>")
    if project.get("subtitle"):
        tp_parts.append(f"<h2>{html.escape(project['subtitle'])}</h2>")
    if meta["tagline"]:
        tp_parts.append(f"<p class='first' style='text-align:center;font-style:italic;'>{html.escape(meta['tagline'])}</p>")
    if meta["publisher"] or meta["publication_place_and_year"]:
        pub_txt = " • ".join(x for x in [meta["publisher"], meta["publication_place_and_year"]] if x)
        tp_parts.append(f"<p class='publisher'>{html.escape(pub_txt)}</p>")
    tp_parts.append("</div>")

    title_item = epub.EpubHtml(title="Strona tytułowa", file_name="title_page.xhtml", lang=lang_code)
    title_item.content = "\n".join(tp_parts).encode("utf-8")
    title_item.add_item(nav_css)
    book.add_item(title_item)

    front_items = [title_item]

    if meta["dedication"] or meta["epigraph_text"]:
        ded_parts = []
        if meta["dedication"]:
            ded_parts.append(f"<p class='dedication'>{html.escape(meta['dedication'])}</p>")
        if meta["epigraph_text"]:
            ded_parts.append(f"<p class='epigraph'>„{html.escape(meta['epigraph_text'])}”</p>")
            if meta["epigraph_author"]:
                ded_parts.append(
                    f"<p class='first' style='text-align:right;font-size:0.9em;'>— {html.escape(meta['epigraph_author'])}</p>"
                )
        ded_item = epub.EpubHtml(title="Dedykacja", file_name="dedication.xhtml", lang=lang_code)
        ded_item.content = "\n".join(ded_parts).encode("utf-8")
        ded_item.add_item(nav_css)
        book.add_item(ded_item)
        front_items.append(ded_item)

    epub_chapters = []
    for ch in project.get("chapters", []):
        ch_title_full = f"{ch['chapter_number']}. {ch['title']}"
        c_item = epub.EpubHtml(
            title=ch_title_full,
            file_name=f"chap_{ch['chapter_number']:03d}.xhtml",
            lang=lang_code,
        )
        body_parts = [f"<h1>{ch['chapter_number']}</h1>", f"<h2>{html.escape(ch['title'])}</h2>"]
        written_scenes = [s for s in ch.get("scenes", []) if s.get("content", "").strip()]
        for s_idx, sc in enumerate(written_scenes):
            if s_idx > 0:
                body_parts.append("<p class='scene-break'>* * *</p>")
            for p_idx, para in enumerate(_split_paragraphs(sc["content"])):
                esc = html.escape(para)
                cls = " class='first'" if p_idx == 0 else ""
                body_parts.append(f"<p{cls}>{esc}</p>")
        c_item.content = "\n".join(body_parts).encode("utf-8")
        c_item.add_item(nav_css)
        book.add_item(c_item)
        epub_chapters.append(c_item)

    book.toc = tuple(epub_chapters)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = front_items + ["nav"] + epub_chapters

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
    def __init__(self, book_title: str, font_family_name: str, front_matter_pages: int = 1):
        super().__init__(format="A5")
        self.book_title = book_title
        self.font_family_name = font_family_name
        self.front_matter_pages = front_matter_pages

    def footer(self):
        if self.page_no() > self.front_matter_pages:
            self.set_y(-12)
            self.set_font(self.font_family_name, "", 9)
            self.set_text_color(120, 120, 120)
            self.cell(0, 8, str(self.page_no()), align="C")


def export_pdf(project: Dict[str, Any]) -> bytes:
    """Generuje książkowy PDF (format A5) z pełnoekranową okładką na 1. stronie, stroną tytułową i dedykacją."""
    meta = _get_cover_meta(project)
    cover_path = get_cover_png_path(project["id"])
    font_info = _find_windows_unicode_fonts()
    fam = font_info["family"] if font_info else "Helvetica"

    front_pages = 1 + (1 if cover_path.exists() else 0) + (1 if (meta["dedication"] or meta["epigraph_text"]) else 0)
    pdf = _NovelPDF(project["title"], fam, front_matter_pages=front_pages)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)

    if font_info:
        pdf.add_font(fam, "", font_info["regular"])
        pdf.add_font(fam, "B", font_info["bold"])
        pdf.add_font(fam, "I", font_info["italic"])

    # 1. Pełnoekranowa okładka (A5 full-bleed)
    if cover_path.exists():
        pdf.set_auto_page_break(auto=False)
        pdf.add_page()
        pdf.image(str(cover_path), x=0, y=0, w=pdf.w, h=pdf.h)
        pdf.set_auto_page_break(auto=True, margin=18)

    # 2. Strona tytułowa wydawnicza
    pdf.add_page()
    pdf.set_text_color(20, 20, 20)
    if meta["series_name"]:
        pdf.ln(6)
        pdf.set_font(fam, "I", 9.5)
        pdf.multi_cell(0, 5, meta["series_name"].upper(), align="C")
    else:
        pdf.ln(14)

    pdf.ln(22)
    if meta["author_name"]:
        pdf.set_font(fam, "", 13)
        pdf.multi_cell(0, 7, meta["author_name"], align="C")
        pdf.ln(4)

    pdf.set_font(fam, "B", 21)
    pdf.multi_cell(0, 10, project["title"], align="C")
    if project.get("subtitle"):
        pdf.ln(3)
        pdf.set_font(fam, "I", 12)
        pdf.multi_cell(0, 7, project["subtitle"], align="C")
    if meta["tagline"]:
        pdf.ln(6)
        pdf.set_font(fam, "I", 10)
        pdf.multi_cell(0, 5.5, meta["tagline"], align="C")

    if meta["publisher"] or meta["publication_place_and_year"]:
        pdf.set_y(-34)
        pdf.set_font(fam, "", 10)
        pub_txt = "\n".join(x for x in [meta["publisher"], meta["publication_place_and_year"]] if x)
        pdf.multi_cell(0, 5.5, pub_txt, align="C")

    # 3. Karta dedykacji i motta
    if meta["dedication"] or meta["epigraph_text"]:
        pdf.add_page()
        pdf.ln(35)
        if meta["dedication"]:
            pdf.set_font(fam, "I", 11)
            pdf.multi_cell(0, 6.5, meta["dedication"], align="C")
            pdf.ln(18)
        if meta["epigraph_text"]:
            pdf.set_left_margin(45)
            pdf.set_font(fam, "I", 10)
            pdf.multi_cell(0, 5.8, f"„{meta['epigraph_text']}”", align="R")
            if meta["epigraph_author"]:
                pdf.ln(1.5)
                pdf.set_font(fam, "", 9.5)
                pdf.multi_cell(0, 5, f"— {meta['epigraph_author']}", align="R")
            pdf.set_left_margin(18)

    # 4. Rozdziały właściwe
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
