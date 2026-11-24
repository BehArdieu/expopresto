"""Tests de la mise en page Word, sans appel réseau."""

from datetime import datetime
from io import BytesIO

import pytest
from docx import Document
from docx.shared import Cm

from core.ai import ExportError
from core.docx_generator import (
    build_download_filename,
    find_word_template,
    generate_docx,
    save_local_copy,
)
from core.schemas import Expose
from tests.test_schemas import valid_payload


def test_document_contains_the_expose_structure() -> None:
    expose = Expose.model_validate(valid_payload())
    payload = generate_docx(
        expose,
        generated_at=datetime(2026, 11, 22, 9, 0),
        cover_lines=[
            "REPUBLIQUE DU BENIN",
            "COLLEGE D'ENSEIGNEMENT GENERAL",
            "DE PAHOU",
        ],
        subject="Philosophie",
        academic_year_label="2026-2027",
        part_numbering="I. II. III.",
        sub_numbering="Sans numéro",
    )
    document = Document(BytesIO(payload))
    texts = [paragraph.text for paragraph in document.paragraphs]
    styles = {paragraph.text: paragraph.style.name for paragraph in document.paragraphs}

    assert "REPUBLIQUE DU BENIN" in texts
    assert "COLLEGE D'ENSEIGNEMENT GENERAL" in texts
    assert "DE PAHOU" in texts
    assert "Philosophie" in texts
    assert f"THEME : {expose.title}" in texts
    assert "ANNEE ACADEMIQUE" in texts
    assert "2026-2027" in texts
    assert "PLAN" in texts
    assert "INTRODUCTION" in texts
    assert "I. D'où vient l'eau" in texts
    assert "CONCLUSION" in texts
    assert "BIBLIOGRAPHIE" in texts
    assert styles["INTRODUCTION"] == "Heading 1"
    assert styles["I. D'où vient l'eau"] == "Heading 1"
    assert styles["Captage"] == "List Bullet"
    assert styles[expose.introduction[0]] == "Normal"
    assert "Notes pour l'orateur" in texts
    assert "Questions possibles du public" in texts
    assert any(
        "Les sources doivent être vérifiées avant utilisation." in text for text in texts
    )
    assert any(text.startswith("Temps de parole estimé") for text in texts)
    assert "1. D'où vient l'eau de notre ville ?" in texts
    assert "1. Agence de l'eau — https://www.eaufrance.fr" in texts
    assert len(document.sections) == 2
    assert document.element.xml.count('w:type="page"') >= 2
    assert "wp:anchor" in document.element.xml
    assert payload.startswith(b"PK")


def test_layout_uses_consistent_margins_spacing_and_footer() -> None:
    expose = Expose.model_validate(valid_payload())
    document = Document(BytesIO(generate_docx(expose)))
    body = document.sections[1]

    # Word arrondit les marges au twip : 2,5 cm revient à quelques EMU près.
    for margin in (
        body.top_margin,
        body.bottom_margin,
        body.left_margin,
        body.right_margin,
    ):
        assert abs(margin - Cm(2.5)) < 1000
    assert document.styles["Normal"].paragraph_format.line_spacing == 1.15
    assert document.styles["Normal"].font.name == "Times New Roman"
    header = " ".join(paragraph.text for paragraph in body.header.paragraphs)
    assert expose.title in header


def test_cover_prints_the_group_and_the_supervisor() -> None:
    expose = Expose.model_validate(valid_payload())
    document = Document(
        BytesIO(
            generate_docx(
                expose,
                subject="Histoire",
                group_members=["Amina K.", "Jean D."],
                supervisor="M. Agossa",
                academic_year_label="2025-2026",
                part_numbering="A. B. C.",
                sub_numbering="1.1  1.2  1.3",
            )
        )
    )
    texts = [paragraph.text for paragraph in document.paragraphs]
    cells = " ".join(
        cell.text for table in document.tables for row in table.rows for cell in row.cells
    )
    assert "Histoire" in texts
    assert "2025-2026" in texts
    assert "A. D'où vient l'eau" in texts
    assert "1.1 Captage" in texts
    assert "Amina K." in cells
    assert "Jean D." in cells
    assert "M. Agossa" in cells


def test_blank_cover_lines_are_omitted() -> None:
    expose = Expose.model_validate(valid_payload())
    document = Document(BytesIO(generate_docx(expose, subject="", academic_year_label="")))
    texts = [paragraph.text for paragraph in document.paragraphs]
    assert "REPUBLIQUE DU BENIN" not in texts
    assert "ANNEE ACADEMIQUE" not in texts
    assert "1. D'où vient l'eau" in texts
    assert "a. Captage" in texts


def test_speaker_notes_follow_the_hierarchy_only_when_requested() -> None:
    expose = Expose.model_validate(valid_payload())

    without_notes = Document(BytesIO(generate_docx(expose, include_speaker_notes=False)))
    without_text = [paragraph.text for paragraph in without_notes.paragraphs]
    assert "Notes de l'orateur" not in without_text
    assert "Notes pour l'orateur" in without_text
    assert "Ouvrir avec une question." in without_text

    with_notes = Document(BytesIO(generate_docx(expose, include_speaker_notes=True)))
    styles = {paragraph.text: paragraph.style.name for paragraph in with_notes.paragraphs}
    assert styles["Ouvrir avec une question."] == "Normal"
    assert styles["Montrer le schéma du réseau."] == "Normal"
    assert styles["Notes pour l'orateur"] == "Heading 1"
    note_levels = [
        paragraph.style.name
        for paragraph in with_notes.paragraphs
        if paragraph.text == "Notes de l'orateur"
    ]
    assert note_levels[0] == "Heading 2"
    assert "Heading 3" in note_levels
    assert note_levels[-1] == "Heading 2"


def test_custom_template_keeps_its_footer_and_drops_old_body(tmp_path) -> None:
    template = tmp_path / "modele_expose.docx"
    source = Document()
    source.add_paragraph("ANCIEN-CONTENU")
    source.sections[0].footer.paragraphs[0].text = "PIED-MODELE"
    source.save(template)
    expose = Expose.model_validate(valid_payload())

    document = Document(BytesIO(generate_docx(expose, template_path=template)))
    texts = [paragraph.text for paragraph in document.paragraphs]
    footer = " ".join(paragraph.text for paragraph in document.sections[0].footer.paragraphs)

    assert "ANCIEN-CONTENU" not in texts
    assert expose.title in texts
    assert "PIED-MODELE" in footer
    assert expose.title in footer


def test_unreadable_template_explains_what_to_do(tmp_path) -> None:
    template = tmp_path / "modele_expose.docx"
    template.write_bytes(b"ceci n'est pas un docx")
    expose = Expose.model_validate(valid_payload())

    with pytest.raises(ExportError, match="modele_expose.docx"):
        generate_docx(expose, template_path=template)


def test_local_copy_is_written_in_the_chosen_folder(tmp_path) -> None:
    content = b"PK document"
    path = save_local_copy(
        content,
        "expose.docx",
        directory=tmp_path,
        moment=datetime(2026, 11, 23, 21, 30, 0),
    )

    assert path.parent == tmp_path
    assert path.name == "expose-20261123-213000.docx"
    assert path.read_bytes() == content


def test_word_template_is_detected_only_when_the_file_exists(tmp_path) -> None:
    assert find_word_template(tmp_path) is None
    template = tmp_path / "modele_expose.docx"
    template.write_bytes(b"placeholder")
    assert find_word_template(tmp_path) == template


def test_control_characters_still_produce_a_valid_document() -> None:
    payload = valid_payload()
    payload["titre"] = "L'eau\x00"
    expose = Expose.model_validate(payload)

    document = Document(BytesIO(generate_docx(expose)))

    assert any("L'eau" in paragraph.text for paragraph in document.paragraphs)


def test_download_filename_is_ascii_and_safe() -> None:
    assert build_download_filename("L'eau, un bien commun !") == "l-eau-un-bien-commun.docx"
    assert build_download_filename("***") == "expose.docx"
