"""Tests de la mise en page Word, sans appel réseau."""

from datetime import datetime
from io import BytesIO

from docx import Document

from core.docx_generator import build_download_filename, generate_docx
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
    assert "2. D'où vient l'eau" in texts
    assert styles[expose.title] == "Title"
    assert styles["Introduction"] == "Heading 1"
    assert styles[expose.sections[0].title] == "Heading 1"
    assert styles["Captage"] == "List Bullet"
    assert styles[expose.introduction[0]] == "Normal"
    assert "1. Agence de l'eau — https://www.eaufrance.fr" in texts
    assert document.element.xml.count('w:type="page"') >= 3
    assert payload.startswith(b"PK")


def test_control_characters_still_produce_a_valid_document() -> None:
    payload = valid_payload()
    payload["titre"] = "L'eau\x00"
    expose = Expose.model_validate(payload)

    document = Document(BytesIO(generate_docx(expose)))

    assert any(paragraph.text == "L'eau" for paragraph in document.paragraphs)


def test_download_filename_is_ascii_and_safe() -> None:
    assert build_download_filename("L'eau, un bien commun !") == "l-eau-un-bien-commun.docx"
    assert build_download_filename("***") == "expose.docx"
