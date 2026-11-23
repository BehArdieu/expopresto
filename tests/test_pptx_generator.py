"""Tests du diaporama, sans appel réseau."""

from io import BytesIO

from pptx import Presentation

from core.pptx_generator import generate_pptx
from core.schemas import Expose
from tests.test_schemas import valid_payload


def _expose_with_notes() -> Expose:
    payload = valid_payload()
    payload["notes_introduction"] = ["Accrocher l'auditoire."]
    payload["sections"][0]["notes"] = ["Expliquer le schéma."]
    payload["notes_conclusion"] = ["Terminer sur une question."]
    return Expose.model_validate(payload)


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
    assert "Sources" in joined
    assert len(presentation.slides) == 6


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
    assert "Accrocher l'auditoire." in noted
    assert "Expliquer le schéma." in noted
    assert "Terminer sur une question." in noted
