"""Interface Streamlit d'Expo Presto."""

import logging

import streamlit as st

from core.ai import (
    ExpoPrestoError,
    ExposeRequest,
    generate_expose,
)
from core.config import load_settings
from core.docx_generator import build_download_filename, generate_docx
from core.schemas import Expose

logging.basicConfig(level=logging.INFO)

AUDIENCES = ("Collège", "Lycée", "Université", "Professionnel")
LANGUAGES = ("Français", "Anglais", "Espagnol", "Allemand", "Italien")

RESULT_EXPOSE = "result_expose"
RESULT_DOCX = "result_docx"
RESULT_FILENAME = "result_filename"

FORM_DEFAULTS = {
    "theme": "",
    "audience": AUDIENCES[0],
    "duration_minutes": 10,
    "page_count": 4,
    "language": LANGUAGES[0],
    "extra_instructions": "",
}


def main() -> None:
    """Affiche le formulaire, lance la génération et propose le téléchargement."""
    _configure_page()
    _ensure_form_state()
    _render_header()

    settings = load_settings()
    if not settings.openai_api_key:
        st.warning(
            "Aucune clé API détectée. Créez un fichier .env à partir de "
            ".env.example et renseignez OPENAI_API_KEY, puis relancez l'application."
        )
    else:
        st.caption(f"Modèle configuré : {settings.openai_model}")

    submitted = _render_form()
    _render_reset()

    if submitted:
        _clear_result()
        request = _read_request()
        if request is None:
            st.warning("Indiquez un thème pour générer l'exposé.")
        else:
            _generate(request)

    _render_result()


def _configure_page() -> None:
    st.set_page_config(page_title="Expo Presto", page_icon="📄", layout="centered")


def _ensure_form_state() -> None:
    for key, value in FORM_DEFAULTS.items():
        st.session_state.setdefault(key, value)


def _render_header() -> None:
    st.title("Expo Presto")
    st.subheader("Un thème. Un exposé. Presto.")
    st.info(
        "Le contenu généré doit être relu avant toute utilisation. "
        "Les sources proposées sont des pistes à vérifier : elles peuvent être "
        "incomplètes ou inexactes."
    )


def _render_form() -> bool:
    with st.form("expose_form"):
        st.text_input("Thème de l'exposé", key="theme", max_chars=500)
        st.selectbox("Public visé", AUDIENCES, key="audience")
        duration_column, pages_column = st.columns(2)
        with duration_column:
            st.number_input(
                "Durée de l'exposé en minutes",
                min_value=1,
                max_value=90,
                step=1,
                key="duration_minutes",
            )
        with pages_column:
            st.number_input(
                "Nombre de pages souhaité",
                min_value=1,
                max_value=20,
                step=1,
                key="page_count",
            )
        st.selectbox("Langue", LANGUAGES, key="language")
        st.text_area(
            "Contraintes ou consignes supplémentaires",
            key="extra_instructions",
            max_chars=2000,
            height=120,
        )
        return st.form_submit_button("Générer l'exposé", type="primary")


def _render_reset() -> None:
    st.button("Réinitialiser", on_click=_reset)


def _reset() -> None:
    for key, value in FORM_DEFAULTS.items():
        st.session_state[key] = value
    _clear_result()


def _clear_result() -> None:
    st.session_state.pop(RESULT_EXPOSE, None)
    st.session_state.pop(RESULT_DOCX, None)
    st.session_state.pop(RESULT_FILENAME, None)


def _read_request() -> ExposeRequest | None:
    theme = str(st.session_state.theme).strip()
    if not theme:
        return None
    instructions = str(st.session_state.extra_instructions).strip()
    return ExposeRequest(
        theme=theme,
        audience=str(st.session_state.audience),
        duration_minutes=int(st.session_state.duration_minutes),
        page_count=int(st.session_state.page_count),
        language=str(st.session_state.language),
        extra_instructions=instructions,
    )


def _generate(request: ExposeRequest) -> None:
    try:
        with st.spinner("Génération de votre exposé…"):
            expose = generate_expose(request)
            document = generate_docx(expose)
    except ExpoPrestoError as exc:
        st.error(str(exc))
        return
    except Exception:
        logging.getLogger(__name__).exception("Erreur inattendue pendant la génération.")
        st.error(
            "Une erreur inattendue s'est produite. Réessayez. "
            "Le détail technique est affiché dans le terminal qui lance Streamlit."
        )
        return

    st.session_state[RESULT_EXPOSE] = expose.model_dump(by_alias=True)
    st.session_state[RESULT_DOCX] = document
    st.session_state[RESULT_FILENAME] = build_download_filename(expose.title)


def _render_result() -> None:
    payload = st.session_state.get(RESULT_EXPOSE)
    document = st.session_state.get(RESULT_DOCX)
    filename = st.session_state.get(RESULT_FILENAME)
    if not payload or document is None or not filename:
        return

    expose = Expose.model_validate(payload)
    st.success("Votre exposé est prêt.")
    st.header(expose.title)
    st.markdown(f"*{expose.subtitle}*")
    st.metric("Sections générées", len(expose.sections))
    st.subheader("Aperçu du plan")
    for index, section in enumerate(expose.sections, start=1):
        st.markdown(f"{index}. {section.title}")

    st.download_button(
        label="Télécharger l'exposé (.docx)",
        data=document,
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


if __name__ == "__main__":
    main()
