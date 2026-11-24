"""Tests du diaporama, sans appel réseau."""

import base64
from io import BytesIO

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from core.pptx_generator import generate_pptx
from core.schemas import Expose
from tests.test_schemas import valid_payload


def _expose_with_notes() -> Expose:
    return Expose.model_validate(valid_payload())


def test_slideshow_contains_the_plan_and_the_section() -> None:
    presentation = Presentation(BytesIO(generate_pptx(_expose_with_notes())))
    texts = []
    for slide in presentation.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts.append(shape.text_frame.text)

    joined = "\n".join(texts)
    assert "L'eau dans la ville" in joined
    assert "Introduction" in joined
    assert "D'où vient l'eau" in joined
    assert "Sources à vérifier" in joined
    assert "Questions possibles du public" in joined
    assert len(presentation.slides) == 9


def test_speaker_notes_are_added_only_when_requested() -> None:
    expose = _expose_with_notes()
    silent = Presentation(BytesIO(generate_pptx(expose, include_speaker_notes=False)))
    assert all(not slide.has_notes_slide for slide in silent.slides)

    spoken = Presentation(BytesIO(generate_pptx(expose, include_speaker_notes=True)))
    noted = [
        slide.notes_slide.notes_text_frame.text
        for slide in spoken.slides
        if slide.has_notes_slide
    ]
    assert "Ouvrir avec une question." in noted
    assert "Montrer le schéma du réseau." in noted
    assert "Revenir sur l'idée principale." in noted


def test_section_slide_can_show_an_illustration() -> None:
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    presentation = Presentation(
        BytesIO(generate_pptx(_expose_with_notes(), illustrations=[image]))
    )
    section_slide = presentation.slides[3]
    assert any(shape.shape_type == MSO_SHAPE_TYPE.PICTURE for shape in section_slide.shapes)
