"""Tests de la mise en page Word, sans appel réseau."""

from datetime import datetime
from io import BytesIO

import pytest
from docx import Document
from docx.shared import Cm

from core.ai import ExportError
from core.docx_generator import (
    RED,
    add_colored_text,
    build_download_filename,
    find_word_template,
    generate_docx,
    save_local_copy,
)
from core.schemas import Expose
from tests.test_schemas import valid_payload


def test_document_contains_the_expose_structure() -> None:
    expose = Expose.model_validate(valid_payload())
    payload = generate_docx(expose, generated_at=datetime(2026, 11, 22, 9, 0))
    document = Document(BytesIO(payload))
    texts = [paragraph.text for paragraph in document.paragraphs]
    styles = {paragraph.text: paragraph.style.name for paragraph in document.paragraphs}

    assert expose.title in texts
    assert expose.subtitle in texts
    assert "Expo Presto" in texts
    assert any("22 novembre 2026" in text for text in texts)
    assert "Sommaire" in texts
    assert "1. Introduction" in texts
    assert "3. D'où vient l'eau" in texts
    assert styles[expose.title] == "Title"
    assert styles["Introduction"] == "Heading 1"
    assert styles["Développement"] == "Heading 1"
    assert styles[expose.sections[0].title] == "Heading 2"
    assert styles["Captage"] == "List Bullet"
    assert styles[expose.introduction[0]] == "Normal"
    assert "1. Agence de l'eau — https://www.eaufrance.fr" in texts
    assert document.element.xml.count('w:type="page"') >= 3
    assert payload.startswith(b"PK")


def test_layout_uses_consistent_margins_spacing_and_footer() -> None:
    expose = Expose.model_validate(valid_payload())
    document = Document(BytesIO(generate_docx(expose)))
    section = document.sections[0]

    # Word arrondit les marges au twip : 2,5 cm revient à quelques EMU près.
    for margin in (
        section.top_margin,
        section.bottom_margin,
        section.left_margin,
        section.right_margin,
    ):
        assert abs(margin - Cm(2.5)) < 1000
    assert section.different_first_page_header_footer is True
    assert document.styles["Normal"].paragraph_format.line_spacing == 1.15
    footer = " ".join(paragraph.text for paragraph in section.footer.paragraphs)
    assert expose.title in footer
    assert "Expo Presto" in footer


def test_speaker_notes_follow_the_hierarchy_only_when_requested() -> None:
    payload = valid_payload()
    payload["notes_introduction"] = ["Ouvrir avec une question."]
    payload["sections"][0]["notes"] = ["Montrer le schéma du réseau."]
    payload["notes_conclusion"] = ["Revenir sur l'idée principale."]
    expose = Expose.model_validate(payload)

    without_notes = Document(BytesIO(generate_docx(expose, include_speaker_notes=False)))
    without_text = [paragraph.text for paragraph in without_notes.paragraphs]
    assert "Notes de l'orateur" not in without_text
    assert "Ouvrir avec une question." not in without_text

    with_notes = Document(BytesIO(generate_docx(expose, include_speaker_notes=True)))
    styles = {paragraph.text: paragraph.style.name for paragraph in with_notes.paragraphs}
    assert styles["Ouvrir avec une question."] == "Normal"
    assert styles["Montrer le schéma du réseau."] == "Normal"
    assert "Notes de l'orateur" in styles
    note_levels = [
        paragraph.style.name
        for paragraph in with_notes.paragraphs
        if paragraph.text == "Notes de l'orateur"
    ]
    assert note_levels == ["Heading 2", "Heading 3", "Heading 2"]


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

    assert any(paragraph.text == "L'eau" for paragraph in document.paragraphs)


def test_download_filename_is_ascii_and_safe() -> None:
    assert build_download_filename("L'eau, un bien commun !") == "l-eau-un-bien-commun.docx"
    assert build_download_filename("***") == "expose.docx"


def _colored_runs(text: str, keywords: list[str]) -> list[tuple[str, object]]:
    paragraph = Document().add_paragraph()
    add_colored_text(paragraph, text, keywords, RED)
    return [(run.text, run.font.color.rgb) for run in paragraph.runs]


def test_yoga_is_colored_once_without_changing_the_sentence() -> None:
    sentence = "La pratique du yoga apaise."
    runs = _colored_runs(sentence, ["yoga"])

    assert "".join(text for text, _color in runs) == sentence
    assert runs == [
        ("La pratique du ", None),
        ("yoga", RED),
        (" apaise.", None),
    ]
    assert all("<" not in text for text, _color in runs)


def test_yoga_is_colored_each_time_it_appears() -> None:
    sentence = "Le yoga prépare au yoga du soir."
    runs = _colored_runs(sentence, ["yoga"])

    assert "".join(text for text, _color in runs) == sentence
    assert [text for text, color in runs if color == RED] == ["yoga", "yoga"]
    assert runs == [
        ("Le ", None),
        ("yoga", RED),
        (" prépare au ", None),
        ("yoga", RED),
        (" du soir.", None),
    ]


def test_yoga_detection_ignores_case_but_keeps_it() -> None:
    sentence = "Yoga le matin, puis YOGA le soir."
    runs = _colored_runs(sentence, ["yoga"])

    assert "".join(text for text, _color in runs) == sentence
    assert runs == [
        ("Yoga", RED),
        (" le matin, puis ", None),
        ("YOGA", RED),
        (" le soir.", None),
    ]


def test_text_without_keyword_stays_a_single_plain_run() -> None:
    sentence = "Le yogalates reste entier."
    runs = _colored_runs(sentence, ["yoga"])

    assert runs == [(sentence, None)]


def test_punctuation_around_the_keyword_is_preserved() -> None:
    sentence = "Avant (yoga), après."
    runs = _colored_runs(sentence, ["yoga"])

    assert "".join(text for text, _color in runs) == sentence
    assert runs == [
        ("Avant (", None),
        ("yoga", RED),
        ("), après.", None),
    ]


def test_generated_document_colors_body_text_only(monkeypatch) -> None:
    monkeypatch.setattr("core.docx_generator.highlight_keywords", lambda: ("yoga",))
    payload = valid_payload()
    payload["titre"] = "Le yoga au quotidien"
    payload["introduction"] = ["La pratique du yoga apaise."]
    payload["sections"][0]["paragraphes"] = ["Le yoga prépare au yoga du soir."]
    payload["sections"][0]["puces"] = ["Yoga doux"]
    payload["conclusion"] = ["Avant (yoga), après."]
    expose = Expose.model_validate(payload)

    document = Document(BytesIO(generate_docx(expose)))
    by_text = {paragraph.text: paragraph for paragraph in document.paragraphs}

    assert _red_parts(by_text["La pratique du yoga apaise."]) == ["yoga"]
    assert _red_parts(by_text["Le yoga prépare au yoga du soir."]) == ["yoga", "yoga"]
    assert _red_parts(by_text["Yoga doux"]) == ["Yoga"]
    assert _red_parts(by_text["Avant (yoga), après."]) == ["yoga"]
    assert by_text["Yoga doux"].style.name == "List Bullet"
    title = by_text["Le yoga au quotidien"]
    assert all(run.font.color.rgb != RED for run in title.runs)


def _red_parts(paragraph) -> list[str]:
    return [run.text for run in paragraph.runs if run.font.color.rgb == RED]
