"""Mise en page Word d'un exposé validé."""

import re
import unicodedata
from datetime import datetime
from io import BytesIO

from docx import Document
from docx.document import Document as DocumentObject
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from core.schemas import Expose, Section, Source

FRENCH_MONTHS = (
    "",
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)

BRAND_COLOR = RGBColor(0x1F, 0x3A, 0x5F)


def generate_docx(expose: Expose, generated_at: datetime | None = None) -> bytes:
    """Construit le fichier .docx en mémoire."""
    moment = generated_at or datetime.now()
    document = Document()
    _configure_document(document, expose)
    _add_cover(document, expose, moment)
    _add_page_break(document)
    _add_summary(document, expose)
    _add_page_break(document)
    _add_paragraphs(document, "Introduction", expose.introduction)
    for section in expose.sections:
        _add_section(document, section)
    _add_paragraphs(document, "Conclusion", expose.conclusion)
    _add_page_break(document)
    _add_sources(document, expose.sources)
    return _save(document)


def build_download_filename(title: str) -> str:
    """Produit un nom de fichier lisible à partir du titre."""
    normalized = unicodedata.normalize("NFKD", title)
    ascii_title = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_title).strip("-").lower()
    return f"{(slug or 'expose')[:80]}.docx"


def format_generation_date(moment: datetime) -> str:
    """Formate la date sans dépendre de la locale du système."""
    return f"{moment.day} {FRENCH_MONTHS[moment.month]} {moment.year}"


def _configure_document(document: DocumentObject, expose: Expose) -> None:
    section = document.sections[0]
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(12)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.15

    properties = document.core_properties
    properties.title = expose.title
    properties.subject = expose.subtitle
    properties.author = "Expo Presto"
    properties.category = "Exposé"


def _add_cover(document: DocumentObject, expose: Expose, moment: datetime) -> None:
    for _ in range(3):
        document.add_paragraph("")

    title = document.add_paragraph(expose.title, style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    subtitle = document.add_paragraph(style="Normal")
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle_run = subtitle.add_run(expose.subtitle)
    subtitle_run.italic = True
    subtitle_run.font.size = Pt(16)

    document.add_paragraph("")

    brand = document.add_paragraph(style="Normal")
    brand.alignment = WD_ALIGN_PARAGRAPH.CENTER
    brand_run = brand.add_run("Expo Presto")
    brand_run.bold = True
    brand_run.font.size = Pt(14)
    brand_run.font.color.rgb = BRAND_COLOR

    date_line = document.add_paragraph(style="Normal")
    date_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date_run = date_line.add_run(
        f"Date de génération : {format_generation_date(moment)}"
    )
    date_run.font.size = Pt(12)


def _add_summary(document: DocumentObject, expose: Expose) -> None:
    document.add_heading("Sommaire", level=1)
    entries = ["Introduction"]
    entries.extend(section.title for section in expose.sections)
    entries.extend(("Conclusion", "Sources"))
    for index, entry in enumerate(entries, start=1):
        line = document.add_paragraph(f"{index}. {entry}", style="Normal")
        line.paragraph_format.space_after = Pt(4)


def _add_paragraphs(document: DocumentObject, heading: str, paragraphs: list[str]) -> None:
    document.add_heading(heading, level=1)
    for paragraph in paragraphs:
        document.add_paragraph(paragraph, style="Normal")


def _add_section(document: DocumentObject, section: Section) -> None:
    document.add_heading(section.title, level=1)
    for paragraph in section.paragraphs:
        document.add_paragraph(paragraph, style="Normal")
    for bullet in section.bullets:
        document.add_paragraph(bullet, style="List Bullet")


def _add_sources(document: DocumentObject, sources: list[Source]) -> None:
    document.add_heading("Sources", level=1)
    notice = document.add_paragraph(
        "Ces sources sont des pistes proposées par l'IA. Vérifiez chaque référence avant de la citer.",
        style="Normal",
    )
    notice.runs[0].italic = True
    for index, source in enumerate(sources, start=1):
        reference = f"{index}. {source.title}"
        if source.url:
            reference = f"{reference} — {source.url}"
        document.add_paragraph(reference, style="Normal")
        document.add_paragraph(source.comment, style="Normal")


def _add_page_break(document: DocumentObject) -> None:
    document.add_page_break()


def _save(document: DocumentObject) -> bytes:
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
