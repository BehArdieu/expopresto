"""Mise en page Word d'un exposé validé."""

import re
import unicodedata
from datetime import datetime
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentObject
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from core.ai import ExportError, estimate_speaking_minutes
from core.config import PROJECT_ROOT
from core.numbering import DEFAULT_PART_NUMBERING, DEFAULT_SUB_NUMBERING, join_marker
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
MUTED_COLOR = RGBColor(0x55, 0x55, 0x55)
INK = RGBColor(0x00, 0x00, 0x00)
TEMPLATE_NAME = "modele_expose.docx"
COVER_BORDER = PROJECT_ROOT / "assets" / "page_de_garde_bordure.jpg"
WP_INLINE = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline"


def generate_docx(
    expose: Expose,
    generated_at: datetime | None = None,
    *,
    template_path: Path | None = None,
    include_speaker_notes: bool = False,
    audience: str = "",
    duration_minutes: int | None = None,
    subject: str = "",
    group_members: list[str] | None = None,
    supervisor: str = "",
    cover_lines: list[str] | None = None,
    academic_year_label: str = "",
    part_numbering: str = DEFAULT_PART_NUMBERING,
    sub_numbering: str = DEFAULT_SUB_NUMBERING,
) -> bytes:
    """Construit le fichier .docx en mémoire, à partir du modèle s'il est fourni."""
    moment = generated_at or datetime.now()
    document, from_template = _open_document(template_path)
    _configure_document(document, expose, from_template=from_template)
    if from_template:
        _add_cover(
            document,
            expose,
            moment,
            audience=audience,
            duration_minutes=duration_minutes,
        )
        _add_page_break(document)
        _add_summary(document, expose)
    else:
        _add_school_cover(
            document,
            expose,
            subject=subject,
            group_members=group_members or [],
            supervisor=supervisor,
            cover_lines=cover_lines or [],
            academic_year_label=academic_year_label,
        )
        _start_body_section(document, expose)
        _add_plan(document, expose, part_numbering, sub_numbering)
    _add_page_break(document)
    _add_part(
        document,
        "INTRODUCTION",
        expose.introduction,
        expose.introduction_notes,
        include_speaker_notes,
        notes_level=2,
    )
    for index, section in enumerate(expose.sections, start=1):
        _add_section(
            document,
            section,
            include_speaker_notes,
            index,
            part_numbering,
            sub_numbering,
        )
    _add_part(
        document,
        "CONCLUSION",
        expose.conclusion,
        expose.conclusion_notes,
        include_speaker_notes,
        notes_level=2,
    )
    _add_page_break(document)
    _add_speaker_guide(document, expose, audience)
    _add_audience_questions(document, expose)
    _add_sources(document, expose.sources)
    return _save(document)


def find_word_template(directory: Path | None = None) -> Path | None:
    """Retourne modele_expose.docx s'il est présent à côté de l'application."""
    root = directory or PROJECT_ROOT
    candidate = root / TEMPLATE_NAME
    if candidate.is_file():
        return candidate
    return None


def save_local_copy(
    content: bytes,
    filename: str,
    directory: Path | None = None,
    moment: datetime | None = None,
) -> Path:
    """Enregistre une copie dans exports/, avec la date dans le nom."""
    folder = directory or (PROJECT_ROOT / "exports")
    stamp = (moment or datetime.now()).strftime("%Y%m%d-%H%M%S")
    path = Path(filename)
    target = folder / f"{path.stem}-{stamp}{path.suffix}"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        counter = 2
        while target.exists():
            target = folder / f"{path.stem}-{stamp}-{counter}{path.suffix}"
            counter += 1
        target.write_bytes(content)
    except OSError as exc:
        raise ExportError(
            "Impossible d'enregistrer la copie dans le dossier exports/. "
            "Aucun téléchargement n'est perdu : le fichier reste proposé dans la page. "
            "Vérifiez que le dossier du projet est accessible en écriture."
        ) from exc
    return target


def build_download_filename(title: str, extension: str = ".docx") -> str:
    """Produit un nom de fichier lisible à partir du titre."""
    if not extension.startswith("."):
        extension = f".{extension}"
    normalized = unicodedata.normalize("NFKD", title)
    ascii_title = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_title).strip("-").lower()
    return f"{(slug or 'expose')[:80]}{extension}"


def format_generation_date(moment: datetime) -> str:
    """Formate la date sans dépendre de la locale du système."""
    return f"{moment.day} {FRENCH_MONTHS[moment.month]} {moment.year}"


def _open_document(template_path: Path | None) -> tuple[DocumentObject, bool]:
    if template_path is None:
        return Document(), False
    try:
        document = Document(str(template_path))
    except Exception as exc:
        raise ExportError(
            "Le fichier modele_expose.docx est présent, mais il n'a pas pu être ouvert. "
            "Ce n'est pas un document Word valide, ou il est déjà ouvert ailleurs. "
            "Fermez-le, remplacez-le, ou retirez-le pour utiliser la mise en page standard."
        ) from exc
    _clear_body(document)
    return document, True


def _clear_body(document: DocumentObject) -> None:
    body = document.element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def _configure_document(
    document: DocumentObject,
    expose: Expose,
    *,
    from_template: bool,
) -> None:
    properties = document.core_properties
    properties.title = expose.title
    properties.subject = expose.subtitle
    properties.author = "Expo Presto"
    properties.category = "Exposé"

    if not from_template:
        _tune_styles(document)
        cover = document.sections[0]
        cover.top_margin = Cm(1.4)
        cover.bottom_margin = Cm(1.4)
        cover.left_margin = Cm(1.6)
        cover.right_margin = Cm(1.6)
        cover.different_first_page_header_footer = False
        return
    for section in document.sections:
        _write_footer(section.footer, expose.title, replace=False)


def _tune_styles(document: DocumentObject) -> None:
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.15

    heading_1 = document.styles["Heading 1"]
    heading_1.font.name = "Times New Roman"
    heading_1.font.color.rgb = INK
    heading_1.font.size = Pt(22)
    heading_1.paragraph_format.space_before = Pt(16)
    heading_1.paragraph_format.space_after = Pt(8)
    heading_1.paragraph_format.line_spacing = 1.15

    heading_2 = document.styles["Heading 2"]
    heading_2.font.name = "Times New Roman"
    heading_2.font.color.rgb = INK
    heading_2.font.size = Pt(16)
    heading_2.paragraph_format.space_before = Pt(12)
    heading_2.paragraph_format.space_after = Pt(6)
    heading_2.paragraph_format.line_spacing = 1.15

    bullet = document.styles["List Bullet"]
    bullet.font.name = "Times New Roman"
    bullet.font.size = Pt(14)
    bullet.paragraph_format.space_after = Pt(2)
    bullet.paragraph_format.line_spacing = 1.15

    heading_3 = document.styles["Heading 3"]
    heading_3.font.name = "Times New Roman"
    heading_3.font.italic = True
    heading_3.font.size = Pt(12)
    heading_3.font.color.rgb = MUTED_COLOR
    heading_3.paragraph_format.space_before = Pt(8)
    heading_3.paragraph_format.space_after = Pt(4)
    heading_3.paragraph_format.line_spacing = 1.15


def _write_footer(footer, title: str, *, replace: bool) -> None:
    existing = " ".join(paragraph.text.strip() for paragraph in footer.paragraphs)
    if not replace and title in existing:
        return
    if replace or not existing.strip():
        paragraph = footer.paragraphs[0]
        paragraph.text = ""
    else:
        paragraph = footer.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title_run = paragraph.add_run(title)
    title_run.font.size = Pt(9)
    title_run.font.color.rgb = MUTED_COLOR
    title_run.italic = True
    brand_run = paragraph.add_run("   ·   Expo Presto")
    brand_run.font.size = Pt(9)
    brand_run.font.color.rgb = BRAND_COLOR


def _add_cover(
    document: DocumentObject,
    expose: Expose,
    moment: datetime,
    *,
    audience: str,
    duration_minutes: int | None,
) -> None:
    document.add_paragraph("")
    brand = _styled_paragraph(document, "Expo Presto", "Normal")
    brand.alignment = WD_ALIGN_PARAGRAPH.CENTER
    brand.runs[0].bold = True
    brand.runs[0].font.size = Pt(14)
    brand.runs[0].font.color.rgb = BRAND_COLOR
    _add_horizontal_line(document)

    title = _styled_paragraph(document, expose.title, "Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    subtitle = _styled_paragraph(document, expose.subtitle, "Normal")
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.runs[0].italic = True
    subtitle.runs[0].font.size = Pt(16)

    document.add_paragraph("")
    if audience:
        _centered_meta(document, f"Public : {audience}")
    if duration_minutes:
        _centered_meta(document, f"Durée demandée : {duration_minutes} minutes")
    minutes = estimate_speaking_minutes(expose, audience)
    _centered_meta(document, f"Temps de parole estimé : environ {minutes} minutes")
    _centered_meta(document, f"Date de génération : {format_generation_date(moment)}")
    reminder = _styled_paragraph(
        document,
        "Document généré automatiquement. Le texte et les sources sont à relire.",
        "Normal",
    )
    reminder.alignment = WD_ALIGN_PARAGRAPH.CENTER
    reminder.runs[0].italic = True
    reminder.runs[0].font.size = Pt(10)
    reminder.runs[0].font.color.rgb = MUTED_COLOR


def _centered_meta(document: DocumentObject, text: str) -> None:
    paragraph = _styled_paragraph(document, text, "Normal")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.runs[0].font.size = Pt(12)


def _add_horizontal_line(document: DocumentObject) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(12)
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "12")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "1F3A5F")
    borders.append(bottom)
    paragraph._p.get_or_add_pPr().append(borders)


def _add_school_cover(
    document: DocumentObject,
    expose: Expose,
    *,
    subject: str,
    group_members: list[str],
    supervisor: str,
    cover_lines: list[str],
    academic_year_label: str,
) -> None:
    _add_cover_border(document)
    visible_lines = [line.strip() for line in cover_lines if line.strip()]
    for text in visible_lines:
        _centered_line(document, text, 16, space_after=6)
    if subject.strip():
        _centered_line(document, subject.strip(), 22, space_after=12)
    _centered_line(document, f"THEME : {expose.title}", 20, space_after=18)
    if group_members or supervisor.strip():
        _add_identity_table(document, group_members, supervisor)
    if academic_year_label.strip():
        _centered_line(document, "ANNEE ACADEMIQUE", 20, space_after=2)
        _centered_line(document, academic_year_label.strip(), 20)


def _add_cover_border(document: DocumentObject) -> None:
    if not COVER_BORDER.is_file():
        return
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run()
    section = document.sections[0]
    picture = run.add_picture(
        str(COVER_BORDER),
        width=section.page_width,
        height=section.page_height,
    )
    _send_picture_behind_text(run, int(picture.width), int(picture.height))


def _send_picture_behind_text(run, width: int, height: int) -> None:
    drawing = run._r.find(qn("w:drawing"))
    if drawing is None or not len(drawing):
        return
    inline = drawing[0]
    if inline.tag != WP_INLINE:
        return
    graphic = None
    for child in list(inline):
        if child.tag.endswith("graphic"):
            graphic = child
            break
    if graphic is None:
        return
    anchor = OxmlElement("wp:anchor")
    anchor.set("behindDoc", "1")
    anchor.set("locked", "0")
    anchor.set("layoutInCell", "1")
    anchor.set("allowOverlap", "1")
    anchor.set("relativeHeight", "0")
    anchor.set("simplePos", "0")
    anchor.set("distT", "0")
    anchor.set("distB", "0")
    anchor.set("distL", "0")
    anchor.set("distR", "0")
    simple = OxmlElement("wp:simplePos")
    simple.set("x", "0")
    simple.set("y", "0")
    anchor.append(simple)
    position_h = OxmlElement("wp:positionH")
    position_h.set("relativeFrom", "page")
    offset_h = OxmlElement("wp:posOffset")
    offset_h.text = "0"
    position_h.append(offset_h)
    anchor.append(position_h)
    position_v = OxmlElement("wp:positionV")
    position_v.set("relativeFrom", "page")
    offset_v = OxmlElement("wp:posOffset")
    offset_v.text = "0"
    position_v.append(offset_v)
    anchor.append(position_v)
    extent = OxmlElement("wp:extent")
    extent.set("cx", str(width))
    extent.set("cy", str(height))
    anchor.append(extent)
    effect = OxmlElement("wp:effectExtent")
    for edge in ("l", "t", "r", "b"):
        effect.set(edge, "0")
    anchor.append(effect)
    anchor.append(OxmlElement("wp:wrapNone"))
    doc_pr = OxmlElement("wp:docPr")
    doc_pr.set("id", "1")
    doc_pr.set("name", "Bordure de page de garde")
    anchor.append(doc_pr)
    anchor.append(OxmlElement("wp:cNvGraphicFramePr"))
    anchor.append(graphic)
    drawing.replace(inline, anchor)


def _centered_line(
    document: DocumentObject,
    text: str,
    size: int,
    *,
    space_after: int = 0,
) -> None:
    paragraph = _styled_paragraph(document, text or " ", "Normal")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(space_after)
    run = paragraph.runs[0]
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.color.rgb = INK
    if not text:
        run.text = ""


def _add_identity_table(
    document: DocumentObject,
    group_members: list[str],
    supervisor: str,
) -> None:
    table = document.add_table(rows=1, cols=2)
    _hide_table_borders(table)
    left, right = table.rows[0].cells
    _fill_identity_cell(left, "Membres du groupe :", group_members)
    _fill_identity_cell(right, "Sous la direction de :", [supervisor] if supervisor else [])


def _fill_identity_cell(cell, title: str, lines: list[str]) -> None:
    cell.paragraphs[0].text = title
    _mark_times(cell.paragraphs[0], 14, bold=True)
    for line in lines:
        paragraph = cell.add_paragraph(line.strip())
        _mark_times(paragraph, 14, bold=True)


def _mark_times(paragraph, size: int, *, bold: bool) -> None:
    if not paragraph.runs:
        paragraph.add_run(paragraph.text)
        if paragraph.runs:
            paragraph.runs[0].text = paragraph.text
    for run in paragraph.runs:
        run.bold = bold
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.font.color.rgb = INK


def _hide_table_borders(table) -> None:
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "nil")
        element.set(qn("w:sz"), "0")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "auto")
        borders.append(element)
    table._tbl.tblPr.append(borders)


def _start_body_section(document: DocumentObject, expose: Expose) -> None:
    section = document.add_section(WD_SECTION.NEW_PAGE)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    header = section.header.paragraphs[0]
    header.text = expose.title
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _mark_times(header, 12, bold=False)
    footer = section.footer.paragraphs[0]
    footer.text = ""


def _add_plan(
    document: DocumentObject,
    expose: Expose,
    part_numbering: str,
    sub_numbering: str,
) -> None:
    _centered_line(document, "PLAN", 36, space_after=16)
    _plan_line(document, "INTRODUCTION", bold=True, size=16)
    for index, section in enumerate(expose.sections, start=1):
        _plan_line(
            document,
            join_marker(index, part_numbering, section.title),
            bold=True,
            size=14,
        )
        for sub_index, bullet in enumerate(section.bullets, start=1):
            _plan_line(
                document,
                join_marker(sub_index, sub_numbering, bullet, parent=index),
                bold=False,
                size=13,
            )
    _plan_line(document, "CONCLUSION", bold=True, size=16)
    _plan_line(document, "BIBLIOGRAPHIE", bold=True, size=16)


def _plan_line(document: DocumentObject, text: str, *, bold: bool, size: int) -> None:
    paragraph = _styled_paragraph(document, text, "Normal")
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.left_indent = Cm(1 if bold else 2)
    for run in paragraph.runs:
        run.bold = bold
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.font.color.rgb = INK


def _add_summary(document: DocumentObject, expose: Expose) -> None:
    _heading(document, "Sommaire", 1)
    entries = ["Introduction", "Développement"]
    entries.extend(section.title for section in expose.sections)
    entries.extend(
        (
            "Conclusion",
            "Notes pour l'orateur",
            "Questions possibles du public",
            "Sources à vérifier",
        )
    )
    for index, entry in enumerate(entries, start=1):
        line = _styled_paragraph(document, f"{index}. {entry}", "Normal")
        line.paragraph_format.space_after = Pt(4)


def _add_part(
    document: DocumentObject,
    heading: str,
    paragraphs: list[str],
    notes: list[str],
    include_speaker_notes: bool,
    *,
    notes_level: int,
) -> None:
    title = _heading(document, heading, 1)
    _mark_times(title, 22, bold=True)
    for paragraph in paragraphs:
        body = _styled_paragraph(document, paragraph, "Normal")
        body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        _mark_times(body, 14, bold=False)
    _add_notes(document, notes, include_speaker_notes, notes_level)


def _add_section(
    document: DocumentObject,
    section: Section,
    include_speaker_notes: bool,
    index: int = 1,
    part_numbering: str = DEFAULT_PART_NUMBERING,
    sub_numbering: str = DEFAULT_SUB_NUMBERING,
) -> None:
    heading = _heading(
        document,
        join_marker(index, part_numbering, section.title),
        1,
    )
    _mark_times(heading, 22, bold=True)
    for paragraph in section.paragraphs:
        body = _styled_paragraph(document, paragraph, "Normal")
        body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        _mark_times(body, 14, bold=False)
    for sub_index, bullet in enumerate(section.bullets, start=1):
        if sub_numbering == "Sans numéro":
            item = _styled_paragraph(document, bullet, "List Bullet")
        else:
            item = _styled_paragraph(
                document,
                join_marker(sub_index, sub_numbering, bullet, parent=index),
                "Normal",
            )
        _mark_times(item, 14, bold=False)
    _add_notes(document, section.notes, include_speaker_notes, 3)


def _add_notes(
    document: DocumentObject,
    notes: list[str],
    include_speaker_notes: bool,
    level: int,
) -> None:
    if not include_speaker_notes or not notes:
        return
    _heading(document, "Notes de l'orateur", level)
    for note in notes:
        paragraph = _styled_paragraph(document, note, "Normal")
        paragraph.runs[0].italic = True


def _add_speaker_guide(document: DocumentObject, expose: Expose, audience: str) -> None:
    _heading(document, "Notes pour l'orateur", 1)
    minutes = estimate_speaking_minutes(expose, audience)
    notice = _styled_paragraph(
        document,
        f"Temps de parole estimé : environ {minutes} minutes pour le texte rédigé, hors notes. "
        "Chaque note indique l'idée à développer à l'oral.",
        "Normal",
    )
    notice.runs[0].italic = True
    _add_note_block(document, "Pour l'introduction", expose.introduction_notes)
    for section in expose.sections:
        _add_note_block(document, section.title, section.notes)
    _add_note_block(document, "Pour la conclusion", expose.conclusion_notes)


def _add_note_block(document: DocumentObject, title: str, notes: list[str]) -> None:
    _heading(document, title, 2)
    for note in notes:
        paragraph = _styled_paragraph(document, note, "Normal")
        paragraph.runs[0].italic = True


def _add_audience_questions(document: DocumentObject, expose: Expose) -> None:
    _heading(document, "Questions possibles du public", 1)
    notice = _styled_paragraph(
        document,
        "Préparez une réponse courte. N'inventez ni chiffre ni citation.",
        "Normal",
    )
    notice.runs[0].italic = True
    for index, question in enumerate(expose.audience_questions, start=1):
        _styled_paragraph(document, f"{index}. {question}", "Normal")


def _add_sources(document: DocumentObject, sources: list[Source]) -> None:
    _heading(document, "BIBLIOGRAPHIE", 1)
    notice = _styled_paragraph(
        document,
        "Les sources doivent être vérifiées avant utilisation. "
        "Ce sont des pistes proposées par l'IA : elles peuvent être incomplètes ou inexactes.",
        "Normal",
    )
    notice.runs[0].italic = True
    for index, source in enumerate(sources, start=1):
        reference = f"{index}. {source.title}"
        if source.url:
            reference = f"{reference} — {source.url}"
        _styled_paragraph(document, reference, "Normal")
        _styled_paragraph(document, source.comment, "Normal")


def _heading(document: DocumentObject, text: str, level: int):
    try:
        return document.add_heading(text, level=level)
    except KeyError as exc:
        raise ExportError(_missing_style_message(str(exc))) from exc


def _styled_paragraph(document: DocumentObject, text: str, style: str):
    try:
        return document.add_paragraph(text, style=style)
    except KeyError as exc:
        raise ExportError(_missing_style_message(style)) from exc


def _missing_style_message(style: str) -> str:
    return (
        f"Le modèle Word n'a pas le style « {style} », nécessaire à la mise en page. "
        "Partez d'un document Word ordinaire pour créer modele_expose.docx, "
        "ou retirez ce fichier pour retrouver la mise en page standard."
    )


def _add_page_break(document: DocumentObject) -> None:
    document.add_page_break()


def _save(document: DocumentObject) -> bytes:
    buffer = BytesIO()
    try:
        document.save(buffer)
    except Exception as exc:
        raise ExportError(
            "Le document Word n'a pas pu être assemblé. Relancez la génération."
        ) from exc
    return buffer.getvalue()
