"""Parcours de l'interface, sans serveur et sans appel réseau."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from core.ai import MissingAPIKeyError
from core.schemas import Expose
from tests.test_schemas import valid_payload

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"
GENERATE = "FormSubmitter:expose_form-Générer l'exposé"


def _app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=30)


def test_form_shows_the_requested_controls() -> None:
    app = _app()
    app.run()

    assert app.title[0].value == "Expo Presto"
    assert app.subheader[0].value == "Un thème. Un exposé. Presto."
    assert "relu" in app.info[0].value
    assert "vérifier" in app.info[0].value
    assert app.text_input[0].label == "Thème de l'exposé"
    assert [field.label for field in app.text_input] == [
        "Thème de l'exposé",
        "Pays ou institution",
        "Tutelle ou ministère",
        "Établissement",
        "Lieu",
        "Matière",
        "Année",
        "Sous la direction de",
    ]
    assert [box.label for box in app.selectbox] == [
        "Public visé",
        "Langue",
        "Format",
        "Niveau de détail",
        "Numérotation des parties",
        "Numérotation des sous-parties",
    ]
    assert app.selectbox[0].value == "Collège"
    assert list(app.selectbox[0].options) == [
        "Collège",
        "Lycée",
        "Université",
        "Professionnel",
    ]
    assert app.selectbox[1].value == "Français"
    assert app.selectbox[2].value == "Word (.docx)"
    assert list(app.selectbox[2].options) == [
        "Word (.docx)",
        "PowerPoint (.pptx)",
        "Word et PowerPoint",
    ]
    assert app.selectbox[3].value == "Standard"
    assert app.selectbox[4].value == "1. 2. 3."
    assert app.selectbox[5].value == "a. b. c."
    assert [box.label for box in app.checkbox] == [
        "Inclure les notes de l'orateur",
        "Demander des sources récentes et fiables",
        "Enregistrer une copie dans exports/",
    ]
    assert [field.label for field in app.number_input] == [
        "Durée de l'exposé en minutes",
        "Nombre de pages souhaité",
    ]
    assert app.number_input[0].value == 10
    assert app.number_input[1].value == 4
    assert [area.label for area in app.text_area] == [
        "Plan imposé",
        "Membres du groupe",
        "Contraintes ou consignes supplémentaires",
    ]
    assert any(field.label == "Sous la direction de" for field in app.text_input)
    assert app.button(key=GENERATE).label == "Générer l'exposé"
    assert app.button(key=GENERATE).proto.type == "primary"
    assert app.button[1].label == "Réinitialiser"


def test_empty_theme_does_not_call_the_model(monkeypatch) -> None:
    def fail_if_called(request: object) -> None:
        raise AssertionError(request)

    monkeypatch.setattr("core.ai.generate_expose", fail_if_called)
    app = _app()
    app.run()
    app.button(key=GENERATE).click().run()

    assert any("thème" in warning.value for warning in app.warning)
    assert not app.success
    assert not app.download_button


def test_successful_generation_offers_a_docx_download(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.ai.generate_expose",
        lambda request: Expose.model_validate(valid_payload()),
    )
    app = _app()
    app.session_state["theme"] = "L'eau dans la ville"
    app.run()
    app.button(key=GENERATE).click().run()

    assert app.success[0].value == "Votre exposé est prêt."
    assert app.header[0].value == "L'eau dans la ville"
    assert app.metric[0].label == "Sections générées"
    assert app.metric[0].value == "3"
    assert any("Temps de parole estimé" in item.value for item in app.caption)
    assert any("D'où vient l'eau" in item.value for item in app.markdown)
    download = app.download_button[0]
    assert download.label == "Télécharger l'exposé (.docx)"
    assert download.proto.url.endswith(".docx")


def test_both_formats_offer_word_and_powerpoint(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.ai.generate_expose",
        lambda request: Expose.model_validate(valid_payload()),
    )
    app = _app()
    app.session_state["theme"] = "L'eau dans la ville"
    app.session_state["output_format"] = "Word et PowerPoint"
    app.session_state["include_speaker_notes"] = True
    app.run()
    app.button(key=GENERATE).click().run()

    labels = [button.label for button in app.download_button]
    assert labels == [
        "Télécharger l'exposé (.docx)",
        "Télécharger le diaporama (.pptx)",
    ]


def test_api_error_is_visible_and_reset_clears_the_form(monkeypatch) -> None:
    def fail(request: object) -> None:
        raise MissingAPIKeyError("Clé absente pour le test.")

    monkeypatch.setattr("core.ai.generate_expose", fail)
    app = _app()
    app.session_state["theme"] = "Les volcans"
    app.session_state["duration_minutes"] = 25
    app.run()
    app.button(key=GENERATE).click().run()

    assert app.error[0].value == "Clé absente pour le test."
    assert not app.download_button

    app.button[1].click().run()
    assert app.session_state["theme"] == ""
    assert app.session_state["duration_minutes"] == 10
    assert app.session_state["page_count"] == 4
    assert not app.error
    assert not app.download_button
