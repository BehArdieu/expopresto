"""Diaporama PowerPoint d'un exposé validé."""

from datetime import datetime
from io import BytesIO

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from core.ai import ExportError
from core.docx_generator import format_generation_date
from core.images import Illustration, illustration_parts
from core.numbering import DEFAULT_PART_NUMBERING, join_marker
from core.schemas import Expose

BRAND = RGBColor(0x1F, 0x3A, 0x5F)
TEXT = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x55, 0x55, 0x55)


def generate_pptx(
    expose: Expose,
    generated_at: datetime | None = None,
    *,
    include_speaker_notes: bool = False,
    audience: str = "",
    duration_minutes: int | None = None,
    part_numbering: str = DEFAULT_PART_NUMBERING,
    illustrations: list[Illustration | bytes | None] | None = None,
) -> bytes:
    """Construit le fichier .pptx en mémoire."""
    moment = generated_at or datetime.now()
    presentation = Presentation()
    presentation.slide_width = Inches(13.333)
    presentation.slide_height = Inches(7.5)
    presentation.core_properties.title = expose.title
    presentation.core_properties.subject = expose.subtitle
    presentation.core_properties.author = "Expo Presto"
    layout = _blank_layout(presentation)
    pictures = list(illustrations or [])

    _add_title_slide(
        presentation,
        layout,
        expose,
        moment,
        audience=audience,
        duration_minutes=duration_minutes,
    )
    _add_content_slide(
        presentation,
        layout,
        "Sommaire",
        _plan(expose, part_numbering),
        [],
    )
    _add_content_slide(
        presentation,
        layout,
        "Introduction",
        _points(expose.introduction, []),
        expose.introduction_notes if include_speaker_notes else [],
    )
    for index, section in enumerate(expose.sections, start=1):
        _add_content_slide(
            presentation,
            layout,
            join_marker(index, part_numbering, section.title),
            _points(section.paragraphs, section.bullets),
            section.notes if include_speaker_notes else [],
            pictures[index - 1] if index - 1 < len(pictures) else None,
        )
    _add_content_slide(
        presentation,
        layout,
        "Conclusion",
        _points(expose.conclusion, []),
        expose.conclusion_notes if include_speaker_notes else [],
    )
    _add_content_slide(
        presentation,
        layout,
        "Questions possibles du public",
        list(expose.audience_questions),
        [],
    )
    _add_content_slide(
        presentation,
        layout,
        "Sources à vérifier",
        _source_lines(expose),
        [],
    )
    return _save(presentation)


def _blank_layout(presentation: Presentation):
    for layout in presentation.slide_layouts:
        if layout.name.lower() == "blank":
            return layout
    return presentation.slide_layouts[-1]


def _add_title_slide(
    presentation: Presentation,
    layout,
    expose: Expose,
    moment: datetime,
    *,
    audience: str,
    duration_minutes: int | None,
) -> None:
    slide = presentation.slides.add_slide(layout)
    _add_accent(slide, presentation.slide_width)
    _add_text(
        slide,
        "Expo Presto",
        Inches(0.8),
        Inches(1.5),
        Inches(11.5),
        Inches(0.5),
        size=16,
        bold=True,
        color=BRAND,
        align=PP_ALIGN.CENTER,
    )
    _add_text(
        slide,
        expose.title,
        Inches(0.8),
        Inches(2.2),
        Inches(11.5),
        Inches(1.8),
        size=40,
        bold=True,
        color=BRAND,
        align=PP_ALIGN.CENTER,
    )
    _add_text(
        slide,
        expose.subtitle,
        Inches(1.2),
        Inches(4.2),
        Inches(10.8),
        Inches(1.0),
        size=22,
        bold=False,
        color=TEXT,
        align=PP_ALIGN.CENTER,
    )
    meta = [f"Date de génération : {format_generation_date(moment)}"]
    if audience:
        meta.append(f"Public : {audience}")
    if duration_minutes:
        meta.append(f"Durée : {duration_minutes} minutes")
    _add_text(
        slide,
        "\n".join(meta),
        Inches(0.8),
        Inches(5.5),
        Inches(11.5),
        Inches(1.2),
        size=16,
        bold=False,
        color=MUTED,
        align=PP_ALIGN.CENTER,
    )


def _add_content_slide(
    presentation: Presentation,
    layout,
    title: str,
    bullets: list[str],
    notes: list[str],
    image: Illustration | bytes | None = None,
) -> None:
    slide = presentation.slides.add_slide(layout)
    _add_accent(slide, presentation.slide_width)
    _add_text(
        slide,
        title,
        Inches(0.7),
        Inches(0.35),
        Inches(12.0),
        Inches(1.0),
        size=32,
        bold=True,
        color=BRAND,
        align=PP_ALIGN.LEFT,
    )
    text_width = Inches(7.2) if image else Inches(11.6)
    body = slide.shapes.add_textbox(Inches(0.8), Inches(1.6), text_width, Inches(5.2))
    if image:
        content, credit = illustration_parts(image)
        slide.shapes.add_picture(BytesIO(content), Inches(8.3), Inches(1.6), Inches(4.4), Inches(4.2))
        if credit:
            _add_text(
                slide,
                credit,
                Inches(8.3),
                Inches(5.9),
                Inches(4.4),
                Inches(1.2),
                size=10,
                bold=False,
                color=MUTED,
                align=PP_ALIGN.LEFT,
            )
    frame = body.text_frame
    frame.word_wrap = True
    for index, bullet in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = bullet
        paragraph.level = 0
        paragraph.font.size = Pt(20)
        paragraph.font.color.rgb = TEXT
        paragraph.space_after = Pt(10)
    if notes:
        slide.notes_slide.notes_text_frame.text = "\n".join(notes)


def _add_accent(slide, width: Emu) -> None:
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, width, Inches(0.12))
    shape.fill.solid()
    shape.fill.fore_color.rgb = BRAND
    shape.line.fill.background()


def _add_text(
    slide,
    text: str,
    left,
    top,
    width,
    height,
    *,
    size: int,
    bold: bool,
    color: RGBColor,
    align,
) -> None:
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = color
    paragraph.alignment = align


def _plan(expose: Expose, part_numbering: str) -> list[str]:
    entries = ["Introduction"]
    entries.extend(
        join_marker(index, part_numbering, section.title)
        for index, section in enumerate(expose.sections, start=1)
    )
    entries.extend(("Conclusion", "Questions possibles du public", "Sources à vérifier"))
    return [f"{index}. {entry}" for index, entry in enumerate(entries, start=1)]


def _points(paragraphs: list[str], bullets: list[str]) -> list[str]:
    raw_points = list(bullets) or list(paragraphs)
    points = []
    for point in raw_points[:6]:
        text = " ".join(point.split())
        if len(text) > 220:
            text = text[:217].rstrip() + "…"
        points.append(text)
    return points or [" "]


def _source_lines(expose: Expose) -> list[str]:
    lines = []
    for source in expose.sources[:6]:
        line = source.title
        if source.url:
            line = f"{line} — {source.url}"
        lines.append(line)
    return lines or ["Sources à compléter."]


def _save(presentation: Presentation) -> bytes:
    buffer = BytesIO()
    try:
        presentation.save(buffer)
    except Exception as exc:
        raise ExportError(
            "Le diaporama n'a pas pu être assemblé. "
            "Relancez la génération. Si seul PowerPoint échoue, choisissez le format Word."
        ) from exc
    return buffer.getvalue()
